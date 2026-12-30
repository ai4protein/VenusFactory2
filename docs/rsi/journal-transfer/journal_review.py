"""Separate numerical implementation and schedule check before any scoring.

This verifier never fits a ranker or computes decision utility. It re-reads the
authenticated projections in input order and independently recomputes all
columns. Only the summary and cryptographic commitments are retained publicly.
"""

from hashlib import sha256
import json
import re
import sys

import journal_blind as b
from scale_review import dataset, reference
from transport import digest, need, pack, write

REPORT = b.ROOT / "reconstruction.json"


def roster():
    """The exact article allocation is fixed before drawing any random order."""
    plan = b.load(b.LOCK)
    need(digest(pack(plan)) == b.seal())
    need(digest(b.plain(b.a.ROSTER).read_bytes()) == plan["roster"])
    return plan["roster"]


def decode(plan, positions, commitments, sets):
    nonces = set()
    used = set()
    checked = set()
    for role, expected in positions.items():
        item = b.load(b.DRAWS / (role + ".json"))
        need(
            set(item) == {"plan", "phase", "rows"}
            and item["plan"] == plan
            and item["phase"] == role
        )
        for entry, loc in zip(item["rows"], expected, strict=True):
            j, s, k = loc
            need(len(entry) == 5 and pack(entry[:3]) == pack(loc))
            i, salt = entry[3:]
            need(type(i) is int and 0 <= i < 12 and sets[j][s][i] == k)
            need(re.fullmatch(r"[0-9a-f]{64}", salt) and salt not in nonces)
            need((j, s, i) not in used and loc not in checked)
            serialized = json.dumps(
                ["linkage-scale", plan, j, s, k, i, salt], separators=(",", ":")
            )
            need(sha256((serialized + "\n").encode()).hexdigest() == commitments[loc])
            nonces.add(salt)
            used.add((j, s, i))
            checked.add(loc)
    need(set(commitments) == checked)
    return len(nonces)


def review(material):
    manifest, matrices, checks = material
    need(b.a.ROSTER.is_file())
    pin = roster()
    # Run the complete private reconstruction, not just the public structural checks.
    data = b.a.reconstruct(False)
    need(digest(pack(data)) == pin)
    slots = data["selected"]["positions"]
    n = manifest["size"]
    need(len(slots) == n == sum(data["selected"]["counts"]) and n == 661)
    sources = b.load(b.ORDER)
    orders = sources["panels"]
    need(sources["plan"] == manifest["plan"] and len(orders) == n)
    for pair in orders:
        need(len(pair) == 2)
        for p in pair:
            need(pack(sorted(p)) == pack(list(range(12))))
    positions = dataset(n)
    total = decode(manifest["plan"], positions, checks, orders)
    need(total == 17 * n)
    required = set(k for row in slots for half in row["panels"] for k in half)
    need(len(required) == n * 24)
    raw = {}
    start = 0
    for part in b.a.source.identity_book():
        buffer = b.a.source.projected_path(part).read_bytes()
        need(sha256(buffer).hexdigest() == part["projection"])
        group = json.loads(buffer)
        for slot in required.intersection(range(start, start + len(group))):
            need(slot not in raw)
            raw[slot] = group[slot - start][-1]
        start += len(group)
        del group, buffer
    need(set(raw) == required and start == 7470000)
    done = 0
    for j, pair in enumerate(slots):
        for s, ids in enumerate(pair["panels"]):
            titles = [raw[ids[k]][2] for k in orders[j][s]]
            for q in range((8, 9)[s]):
                result = reference(titles, *raw[ids[q]][3])
                need(pack(result) == pack(matrices[j][s][q]), "feature reconstruction")
                done += 1
    need(done == total)
    return summary(manifest)


def summary(manifest):
    n = manifest["size"]
    need(type(n) is int and n == 661)
    sizes = {k: len(v) for k, v in dataset(n).items()}
    need(
        sizes
        == dict(
            early=6464,
            teacher=1536,
            support=384 + 12 * (n - 524),
            extra=n - 524,
            test=4 * (n - 524),
            unused=524,
        )
    )
    need(sum(sizes.values()) == 17 * n == manifest["queries"])
    need(manifest["openings"] == sizes and manifest["plan"] == b.seal())
    need(b.load(b.LOCK)["counts"] == [500, n - 500])
    return dict(
        allocation=roster(),
        numerical_reference=digest(b.plain(b.a.source.PRIOR / "scale_review.py").read_bytes()),
        plan=manifest["plan"],
        panels=2 * n,
        articles=24 * n,
        committed_queries=17 * n,
        openings=sizes,
        independent_scores=17 * n * 12 * 12,
        manifest=digest(pack(manifest)),
        source=digest(b.plain(b.ROOT / "journal_review.py").read_bytes()),
    )


def receipt(manifest):
    need(b.plain(REPORT).read_bytes() == pack(summary(manifest)))


if __name__ == "__main__":
    args = sys.argv[1:]
    if args == ["--private"]:
        sys.addaudithook(b.a.source.protect)
        sys.addaudithook(b.a.h.verifier.pairing.protected)
        need(not REPORT.exists() and not REPORT.is_symlink())
        material = b.public()
        answer = review(material)
        need(answer == summary(b.public()[0]))
        write(REPORT, answer)
    elif args != ["--check"]:
        raise SystemExit("Use --private or --check")
    b.prevent_private()
    receipt(b.public()[0])
    print("verified", digest(REPORT.read_bytes()))
