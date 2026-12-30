"""Prepare blinded score arrays. No retrieval accuracy is computed in this module."""

import json
import os
from pathlib import Path
import secrets
import sys

import scale_allocation as a
import scale_features as f
from transport import digest, need, pack, write

ROOT = a.ROOT
PRIVATE = a.source.PRIVATE
DRAWS = PRIVATE / "blinding"
ORDER = DRAWS / "order.json"
LOCK = ROOT / "design.lock"
SUMMARY = ROOT / "design.json"
BLOCK = 80
LOCAL = (
    "DECISIONS.md",
    "scale_blind.py",
    "scale_features.py",
    "scale_capacity.py",
    "test_scale_blind.py",
    "scale_review.py",
    "test_scale_review.py",
    "identity.lock",
    "panels.json",
    "baseline.json",
    "baseline_requests.jsonl",
)
REFERENCE = (
    "GOVERNANCE.md",
    "CAPACITY.md",
    "ANALYSIS.md",
    "MEMORY.md",
    "SIMILARITY.md",
    "transport.py",
    "similarity.py",
    "retrieval.py",
    "valuation.py",
    "controls.py",
    "feasibility.py",
    "contrasts.py",
    "experience.py",
    "succession.py",
    "trial.py",
    "masked.py",
    "open_keys.py",
)
PRIOR = ("handoff_stop.py", "STOP.md", "SUCCESSOR.md", "TRANSFER.md")


def plain(path):
    need(path.resolve() == path.absolute() and not path.is_symlink())
    return path


def load(path):
    buf = plain(path).read_bytes()
    data = json.loads(buf)
    need(buf == pack(data))
    return data


def part(i):
    need(type(i) is int and 0 <= i < 100)
    return ROOT / f"design_{i:02d}.jsonl"


def labels(phase):
    need(phase in f.STAGES)
    return DRAWS / (phase + ".json")


def specification():
    info = a.public()
    need(info["selected"]["ready"] and info["selected"]["counts"][0] == 500)
    counts = info["selected"]["counts"]
    need(128 <= counts[1] <= 320 and len(info["selected"]["positions"]) == sum(counts))
    repo = ROOT.parents[2]
    paths = [
        *(ROOT / k for k in LOCAL),
        *(a.source.b.CITATIONS / k for k in REFERENCE),
        *(a.h.LINKS / k for k in PRIOR),
        *(
            repo / "src/agent/scientist/evidence_lab" / f
            for f in ("paired_memory.py", "offline_replay.py", "return_policy.py")
        ),
    ]
    return dict(
        identity=a.seal(),
        counts=info["selected"]["counts"],
        files={p.relative_to(repo).as_posix(): digest(plain(p).read_bytes()) for p in paths},
        prior=digest(pack(a.source.preflight())),
        roster=digest(plain(a.ROSTER).read_bytes()),
        names=f.FEATURES,
        scale=f.SCALE,
        shard=BLOCK,
    )


def seal():
    data = plain(LOCK).read_bytes()
    need(pack(specification()) == data)
    return digest(data)


def freeze():
    need(not any(p.exists() or p.is_symlink() for p in (LOCK, SUMMARY, DRAWS)))
    need(not list(ROOT.glob("design_*.jsonl")))
    write(LOCK, specification())


def shuffle():
    order = list(range(f.COUNT))
    secrets.SystemRandom().shuffle(order)
    return order


def randomize(size, plan):
    """Single-use exclusive directory. Refuse partial runs and do not redraw a failed panel."""
    need(plain(PRIVATE).is_dir())
    DRAWS.mkdir(mode=0o700)
    sets = [[shuffle(), shuffle()] for _ in range(size)]
    write(ORDER, dict(plan=plan, panels=sets))
    used = set()
    for phase in f.STAGES:
        opened = []
        for j, s, q in f.addresses(size, phase):
            nonce = secrets.token_hex(32)
            need(nonce not in used)
            used.add(nonce)
            opened.append([j, s, q, sets[j][s].index(q), nonce])
        write(labels(phase), dict(plan=plan, phase=phase, rows=opened))
    need(len(used) == size * 17)


def bindings(size, plan):
    """Check the inverse by direct indexing, independently of the code that inverted it."""
    need(plain(DRAWS).is_dir())
    allowed = [ORDER, *(labels(phase) for phase in f.STAGES)]
    need(set(DRAWS.iterdir()) == set(allowed))
    data = load(ORDER)
    need(set(data) == {"plan", "panels"} and data["plan"] == plan)
    orders = f.array(data["panels"], size)
    for pair in orders:
        for order in f.array(pair, 2):
            f.permutation(order)
    seen = set()
    commitments = {}
    for phase in f.STAGES:
        item = load(labels(phase))
        need(
            set(item) == {"plan", "phase", "rows"}
            and item["plan"] == plan
            and item["phase"] == phase
        )
        for loc, row in zip(f.addresses(size, phase), item["rows"], strict=True):
            j, s, k, idx, nonce = f.array(row, 5)
            need(f.position(j, s, k) == loc and loc not in commitments)
            commitments[loc] = f.bind(plan, *loc, idx, nonce)
            need(orders[j][s][idx] == k and nonce not in seen)
            seen.add(nonce)
    need(len(orders) == size and len(seen) == len(commitments) == 17 * size)
    return orders, commitments


def take(panels):
    selected = {k for p in panels for side in p["panels"] for k in side}
    need(len(selected) == 24 * len(panels))
    frame = a.eligible.identity_book()
    records = {}
    for slot, row in a.eligible.stream(frame):
        if slot not in selected:
            continue
        _, _, title, query, _ = row[-1]
        need(slot not in records and len(query) == 2)
        records[slot] = (title, query)
    need(selected == set(records))
    need(pack(frame) == pack(a.eligible.identity_book()))
    return records


def generate(panels, orders, bindings, records):
    for j, p in enumerate(panels):
        signatures = []
        matrices = []
        for s, ids in enumerate(p["panels"]):
            signatures.append([bindings[j, s, k] for k in range(f.LIMITS[s])])
            matrices.append(f.score([records[slot] for slot in ids], orders[j][s], s))
        yield dict(j=j, commitments=signatures, matrices=matrices)


def shards(size):
    for start in range(0, size, BLOCK):
        yield part(start // BLOCK), range(start, min(start + BLOCK, size))


def reconstruct(save):
    plan = seal()
    panels = a.public()["selected"]["positions"]
    size = len(panels)
    if save:
        need(
            not SUMMARY.exists()
            and not SUMMARY.is_symlink()
            and not list(ROOT.glob("design_*.jsonl"))
        )
        randomize(size, plan)
    else:
        need(plain(SUMMARY).is_file())
    orders, commitments = bindings(size, plan)
    rows = generate(panels, orders, commitments, take(panels))
    files = {}
    for path, expected in shards(size):
        block = []
        for j in expected:
            record = next(rows)
            need(record["j"] == j)
            block.append(pack(record))
        raw = b"".join(block)
        need(len(raw) < 6_000_000)
        if save:
            with path.open("xb") as out:
                out.write(raw)
                out.flush()
                os.fsync(out.fileno())
        need(plain(path).read_bytes() == raw)
        files[path.name] = digest(raw)
    need(next(rows, None) is None and plan == seal())
    manifest = dict(
        plan=plan,
        files=files,
        size=size,
        queries=len(commitments),
        openings={name: len(f.addresses(size, name)) for name in f.STAGES},
    )
    if save:
        write(SUMMARY, manifest)
    need(pack(manifest) == plain(SUMMARY).read_bytes())
    return manifest


def validate(record, expected, commitments):
    need(set(record) == {"j", "commitments", "matrices"})
    need(type(record["j"]) is int and record["j"] == expected)
    f.array(record["commitments"], 2)
    for side, panels in enumerate(f.array(record["matrices"], 2)):
        count = f.LIMITS[side]
        tags = f.array(record["commitments"][side], count)
        for k, row in enumerate(f.array(panels, count)):
            f.check_matrix(row)
            key = (expected, side, k)
            need(key not in commitments and f.hexadecimal(tags[k]))
            commitments[key] = tags[k]
    return record["matrices"]


def public():
    plan = seal()
    manifest = load(SUMMARY)
    n = sum(load(LOCK)["counts"])
    files = {}
    commitments = {}
    matrices = {}
    for path, expected in shards(n):
        raw = plain(path).read_bytes()
        files[path.name] = digest(raw)
        need(len(raw) < 6_000_000 and files[path.name] == manifest["files"][path.name])
        for j, line in zip(expected, raw.splitlines(keepends=True), strict=True):
            record = json.loads(line)
            need(pack(record) == line)
            matrices[j] = validate(record, j, commitments)
    need(len(set(commitments.values())) == len(commitments) == 17 * n)
    need(set(ROOT.glob("design_*.jsonl")) == {ROOT / k for k in files})
    expected = dict(
        plan=plan,
        files=files,
        size=n,
        queries=17 * n,
        openings={name: len(f.addresses(n, name)) for name in f.STAGES},
    )
    need(pack(expected) == pack(manifest))
    return manifest, matrices, commitments


def prevent_private(allow=()):
    """Protect earlier experiments and prevent direct access to our masked order."""
    permitted = {plain(p) for p in allow}

    def audit(event, args):
        a.source.protect(event, args)
        a.h.verifier.pairing.protected(event, args)
        if event == "open" and isinstance(args[0], (str, bytes, os.PathLike)):
            p = Path(os.path.abspath(os.fsdecode(args[0])))
            if p.is_relative_to(PRIVATE) and p not in permitted:
                raise PermissionError("masked record")

    sys.addaudithook(audit)


if __name__ == "__main__":
    args = sys.argv[1:]
    if args in (["--build"], ["--check"]):
        sys.addaudithook(a.source.protect)
        sys.addaudithook(a.h.verifier.pairing.protected)
        data = reconstruct(args == ["--build"])
        print("reconstructed", digest(pack(data)))
    elif args == ["--freeze"]:
        prevent_private()
        freeze()
        print("design", seal())
    elif args == ["--public"]:
        prevent_private()
        data, _, _ = public()
        print("checked", digest(pack(data)), data["size"], data["openings"])
    else:
        raise SystemExit("Use --freeze, --build, --check or --public")
