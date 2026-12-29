"""Separate numerical implementation and schedule check before any scoring.

This verifier never fits a ranker or computes decision utility. It re-reads the
authenticated projections in input order and independently recomputes all
columns. Only the summary and cryptographic commitments are retained publicly.
"""

from collections import Counter
from hashlib import sha256
import json
import math
import re
import sys

import heading_blind as b
from transport import digest, need, pack, write

REPORT = b.ROOT / "reconstruction.json"
PIN = "2e3ae9796b5364c28a40d87b16b363a1378330b1d9e170a3d2b84874c2d85e9b"


def suffix(word):
    if len(word) > 5 and word[-3:] == "ies":
        return word[:-3] + "y"
    if len(word) > 4 and word[-1:] == "s" and word[-2:] != "ss":
        return word[:-1]
    return word


def gram(words):
    pieces = set()
    for token in words:
        frame = "^" + token + "$"
        for k in range(4, len(frame) + 1):
            pieces.add(frame[k - 4 : k])
    return pieces


def overlap(x, y):
    total = len(x) + len(y)
    return (2 * len(x & y) / total) if total else 0.0


def consecutive(s):
    return set(zip(s, s[1:]))


def reference(titles, major, other):
    """Scalar formulation. The query fields arrive in natural priority order."""
    need(len(titles) == 12)
    length = math.fsum(map(len, titles)) / 12
    frequencies = Counter(token for doc in titles for token in set(doc))
    weights = {w: math.log1p((12.5 - d) / (d + 0.5)) for w, d in frequencies.items()}
    background = {w for w in weights if frequencies[w] >= 3}

    def embedding(words):
        v = {w: weights[w] * (1 + math.log(n)) for w, n in Counter(words).items() if w in weights}
        norm = math.sqrt(math.fsum(value * value for value in v.values()))
        return {w: val / norm for w, val in v.items()}

    query = major + other
    terms = set(query)
    terms4 = gram(terms)
    bi = consecutive(major[::-1]) | consecutive(other)
    roots = set(map(suffix, terms))
    q = embedding(query)
    ranked = {}
    for i, w in enumerate(major, 1):
        ranked[w] = max(ranked.get(w, 0), 1 / i)
    for i, w in enumerate(other, 1):
        ranked[w] = max(ranked.get(w, 0), 0.5 / i)
    data = []
    for title in titles:
        words = set(title)
        counts = Counter(title)
        adj = 1.2 * (0.25 + 0.75 * len(title) / length)
        bm = {w: weights[w] * v * 2.2 / (v + adj) for w, v in counts.items()}

        def part(kept):
            return math.fsum(bm[w] for w in words.intersection(kept))

        doc = embedding(title)
        data.append(
            (
                part(major[:10]),
                part(terms),
                part(other),
                math.fsum(doc[w] * q[w] for w in words.intersection(q)),
                len(words.intersection(terms)) / len(words),
                math.fsum(weights[w] * ranked[w] for w in words.intersection(ranked)),
                overlap(gram(words), terms4),
                overlap(consecutive(title), bi),
                overlap(set(map(suffix, words)), roots),
                part(background),
                part(terms.difference(background)),
                overlap(words, terms),
            )
        )
    maxima = list(map(max, zip(*data, strict=True)))
    return [
        [
            round((score / peak) * 1_000_000) if peak else 0
            for score, peak in zip(row, maxima, strict=True)
        ]
        for row in data
    ]


def address(j, s, q):
    if s and q == 4:
        return "unused" if j < 224 else "extra"
    if j >= 224 and s and q in (5, 6, 7, 8):
        return "test"
    if j >= 200:
        return "support"
    if j >= 164:
        return "teacher"
    return "early"


def dataset(size):
    positions = {key: [] for key in ("early", "teacher", "support", "extra", "test", "unused")}
    for j in range(size):
        for s, k in ((0, 8), (1, 9)):
            for q in range(k):
                positions[address(j, s, q)].append((j, s, q))
    return positions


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
                ["subject-headings", plan, j, s, k, i, salt], separators=(",", ":")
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
    need(digest(b.a.ROSTER.read_bytes()) == PIN)
    # Run the complete private reconstruction, not just the public structural checks.
    data = b.a.reconstruct(False)
    need(digest(pack(data)) == PIN)
    slots = data["selected"]["positions"]
    n = manifest["size"]
    need(len(slots) == n == 520)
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
    for part in b.a.eligible.identity_book():
        buffer = b.plain(b.a.source.b.path(b.a.source.DIRECTORY, part["part"])).read_bytes()
        need(sha256(buffer).hexdigest() == part["projection"])
        group = json.loads(buffer)
        for slot in required.intersection(range(start, start + len(group))):
            need(slot not in raw)
            raw[slot] = group[slot - start][-1]
        start += len(group)
        del group, buffer
    need(set(raw) == required and start == 2520000)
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
    sizes = {k: len(v) for k, v in dataset(520).items()}
    need(sizes == dict(early=2624, teacher=576, support=3936, extra=296, test=1184, unused=224))
    need(manifest["openings"] == sizes and manifest["size"] == 520 and manifest["queries"] == 8840)
    need(digest(b.plain(b.a.ROSTER).read_bytes()) == PIN)
    return dict(
        allocation=PIN,
        plan=manifest["plan"],
        panels=1040,
        articles=12480,
        committed_queries=8840,
        openings=sizes,
        independent_scores=8840 * 12 * 12,
        manifest=digest(pack(manifest)),
        source=digest(b.plain(b.ROOT / "heading_review.py").read_bytes()),
    )


def receipt(manifest):
    need(b.plain(REPORT).read_bytes() == pack(summary(manifest)))


if __name__ == "__main__":
    args = sys.argv[1:]
    if args == ["--private"]:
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
