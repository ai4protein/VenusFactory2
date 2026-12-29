"""Pure allocation and public reader for masked citation decisions. No file of answers is used."""

import json
from pathlib import Path

from access_xml import inspect
from pairs import PHASES, SLOTS
from series import LOGS, OUTPUTS
from similarity import FEATURES, SCALE
from transport import HERE, digest, lines, need, pack

PLAN = HERE / "assignment.json"
LIMIT = 4_000_000


def assignment(early, late):
    """Allocate by group alone. Each list is one ordered sequence, without replacement."""
    need(all(type(j) is int and j >= 0 for j in [*early, *late]))
    need(len(set(early) | set(late)) == len(early) + len(late))

    def key(j):
        return digest(f"citation-roles-v1/{j}".encode())

    a, b = [sorted(v, key=key) for v in (early, late)]
    need(len(a) >= 84 and len(b) >= 128, "insufficient independent journals")
    fit, a = a[:20], a[20:]
    waves = []
    for n in range(4):
        seq = a[n::4]
        k = min(4, len(seq) // 8)
        waves.append(dict(learn=[seq[i * k : (i + 1) * k] for i in range(4)], assess=seq[4 * k :]))
    return dict(fit=fit, waves=waves, support=[b[6 * i : 6 * i + 6] for i in range(4)], target=b[24:])


def labels(groups):
    ans = [(j, "fit") for j in groups["fit"]]
    for w in groups["waves"]:
        ans.extend((j, "learn") for batch in w["learn"] for j in batch)
        ans.extend((j, "assess") for j in w["assess"])
    ans.extend((j, "support") for batch in groups["support"] for j in batch)
    ans.extend((j, "target") for j in groups["target"])
    out = dict(ans)
    need(len(ans) == len(out))
    return out


def read(path):
    need(not path.is_symlink() and path.is_file())
    data = path.read_bytes()
    obj = json.loads(data)
    need(pack(obj) == data)
    return obj


def members(phase):
    return {r["group"]: r for r in read(OUTPUTS[phase])["membership"]}


def dimensions(phase):
    receipts = inspect(lines(LOGS[phase]))[0]
    return {
        j: tuple(receipts[i]["candidates"] for i, _ in r["papers"]) for j, r in members(phase).items()
    }


def valid(pair, shape):
    need(type(pair) is list and len(pair) == len(shape) == 2)
    for rows, n in zip(pair, shape, strict=True):
        need(type(rows) is list and len(rows) == SLOTS and 12 <= n <= 200)
        for matrix in rows:
            need(type(matrix) is list and len(matrix) == n)
            need(
                all(
                    type(v) is list
                    and len(v) == len(FEATURES)
                    and all(type(x) is int and 0 <= x <= SCALE for x in v)
                    for v in matrix
                )
            )
            need(all(max(c) in (0, SCALE) for c in zip(*matrix, strict=True)))


def shard(phase, counter):
    return f"{PHASES[phase]}_matrix_{counter:03}.jsonl"


def chunks(phase, pairs, limit=LIMIT):
    seq = bytearray()
    k = 1
    for j, values in pairs:
        row = pack([j, values])
        need(len(row) <= limit)
        if len(seq) + len(row) > limit:
            yield shard(phase, k), bytes(seq)
            k += 1
            seq.clear()
        seq.extend(row)
    if seq:
        yield shard(phase, k), bytes(seq)


def meta(roles, hashes):
    return dict(
        groups=roles,
        columns=list(FEATURES),
        scale=SCALE,
        shards=hashes,
        source={p.name: digest(p.read_bytes()) for p in [*OUTPUTS, *LOGS]},
    )


def plan():
    obj = read(PLAN)
    need(set(obj["shards"]) == set(PHASES))
    groups = assignment(*map(members, (0, 1)))
    need(pack(obj) == pack(meta(groups, obj["shards"])))
    need(set(labels(groups)) == set(members(0)) | set(members(1)))
    return obj


def inputs(phase, obj=None):
    """Verify bytewise canonical packing, ownership, order, dimensions, ranges and scaling."""
    if obj is None:
        obj = plan()
    seq = sorted(dimensions(phase).items())
    hashes = obj["shards"][PHASES[phase]]
    need(set(hashes) == {shard(phase, k + 1) for k in range(len(hashes))})
    need({p.name for p in PLAN.parent.glob(f"{PHASES[phase]}_matrix_*.jsonl")} == set(hashes))
    out = {}
    for f in sorted(hashes):
        need(Path(f).name == f)
        p = PLAN.parent / f
        need(not p.is_symlink())
        data = p.read_bytes()
        need(digest(data) == hashes[f] and 0 < len(data) <= LIMIT and data.endswith(b"\n"))
        for line in data.splitlines(keepends=True):
            j, pair = json.loads(line)
            need(pack([j, pair]) == line and type(j) is int and len(out) < len(seq))
            owner, counts = seq[len(out)]
            need(j == owner)
            valid(pair, counts)
            out[j] = pair
    need(len(out) == len(seq))
    need({f: digest(b) for f, b in chunks(phase, out.items())} == hashes)
    return out


if __name__ == "__main__":
    from check_series import audit

    audit()
    info = plan()
    for p in (0, 1):
        size = len(inputs(p, info))
        print(PHASES[p], size, "journal matrices validated")
