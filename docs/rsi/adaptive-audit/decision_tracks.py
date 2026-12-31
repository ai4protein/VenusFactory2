"""Compact numerical decision traces for independent public replay."""
import base64
import zlib

import batch_walk as fast
import proposal_book as book
import rank_data as d
import reference_walk as slow
from rank_data import ROOT, digest, need, np, p
from transport import pack

COMMON = tuple(book.t.MODES.items())
NATIVE = COMMON + (
    ("accept", slow.Condition(gate="accept")),
    ("start", slow.Condition(gate="start")),
    ("no_return", slow.Condition(gate="no_return")),
)
COUNT = (len(COMMON)*6 + len(NATIVE))*len(book.ARMS)
METHOD = "little-endian int16, C order, zlib, base64"
TRACKS = tuple(ROOT / f"track_{i:02}.json" for i in range(book.BLOCKS))


def programs(summary):
    need(len(summary["series"]) == book.BLOCKS*len(book.ARMS))
    out = {}
    for entry in summary["series"]:
        need(set(entry) == {"block", "arm", "offers"})
        b, arm = entry["block"], entry["arm"]
        need(type(b) is int and 0 <= b < book.BLOCKS and arm in book.ARMS)
        need((b, arm) not in out and len(entry["offers"]) == 5)
        out[b, arm] = tuple(p.Rule.parse(v) if v is not None else None for v in entry["offers"])
    for i in range(book.BLOCKS):
        need(len({out[i, name][0] for name in book.ARMS}) == 1)
    return out


def settings():
    for arm in book.ARMS:
        for g in range(6):
            for label, condition in COMMON:
                yield (arm, "judge", g, label), condition
        for label, condition in NATIVE:
            yield (arm, "native", 5, label), condition


KEYS = tuple(k for k, _ in settings())


def check(z, n, pool):
    need(z.dtype == np.int16 and z.shape == (COUNT, n, 5, 14))
    need(n in range(2, 385) and pool in (7, 12))
    need(np.all((z[..., 0] >= 0) & (z[..., 0] <= 5)))
    methods = z[..., 1:4]
    need(np.all((methods >= -1) & (methods <= 5)))
    need(np.all(methods[..., 0] >= 0))
    picks = z[..., 4]
    need(np.all((picks >= 0) & (picks < pool)))
    need(np.all(np.diff(np.sort(picks, axis=2), axis=2) > 0))
    for left in (5, 9):
        sampled = z[..., left:left+3]
        need(np.all((sampled >= 0) & (sampled <= 12)))
        need(np.array_equal(sampled > 0, methods >= 0))
    action = z[..., 8:9]
    need(np.all((action >= 0) & (action <= 2)))
    need(np.all(np.take_along_axis(methods, action, axis=3) >= 0))
    need(np.all((z[..., 12:] >= -1000) & (z[..., 12:] <= 1000)))
    need(not np.any(z[:, :, 0, 12:]))
    for i, (key, condition) in enumerate(settings()):
        arm, name, generation, label = key
        if name == "judge":
            need(np.all(z[i, :, :, 0] == generation))
            need(np.all(methods[i, :, 0, 2] == -1))
            need(np.array_equal(methods[i, :, 1:, 2], methods[i, :, :-1, 0]))
            need(np.array_equal(methods[i, :, 1:, 0], methods[i, :, :-1, 1]))
        else:
            need(np.array_equal(z[i, :, :, 0], methods[i, :, :, 0]))
            winners = np.take_along_axis(methods[i], action[i], axis=2)[..., 0]
            need(np.array_equal(winners[:, :-1], methods[i, :, 1:, 0]))
            need(np.all(methods[i, :, 0, 0] == 0))
            need(np.all((methods[i, :, :, 1] == -1) |
                        (methods[i, :, :, 1] == np.arange(1, 6))))
        if condition.delayed == "empty":
            need(not np.any(z[i, :, :, 12:]))
        if condition.query == "first":
            need(np.all(picks[i] == np.arange(5)))
        if condition.gate == "no_return":
            need(not np.any(action[i] == 2))
        if condition.gate == "accept":
            need(np.array_equal(action[i, ..., 0], (methods[i, ..., 1] >= 0).astype(np.int16)))
    for alternative in book.ARMS[1:]:
        for g in (0, 1):
            for name, _ in COMMON:
                a = KEYS.index((book.ARMS[0], "judge", g, name))
                b = KEYS.index((alternative, "judge", g, name))
                need(np.array_equal(z[a], z[b]))
        for name, _ in NATIVE:
            a = KEYS.index((book.ARMS[0], "native", 5, name))
            b = KEYS.index((alternative, "native", 5, name))
            need(np.array_equal(z[a, :, 0], z[b, :, 0]))


def generate(block, drafts, ref, bank, scalar=False):
    engine = None if scalar else fast.Stage(ref, bank, "evaluate")
    rows = []
    for (arm, name, generation, label), condition in settings():
        chain = drafts[block, arm]
        common = name == "judge"
        current = generation if common else None
        if scalar:
            points = []
            for j in range(bank.n):
                path = slow.simulate(ref, bank, "evaluate", j, chain, condition, common, current)
                points.append([item.step for item in path])
            result = np.asarray(points, dtype=np.int16)
        else:
            result = engine.run(chain, condition, common, current)
        rows.append(result)
    data = np.stack(rows)
    check(data, bank.n, bank.pool)
    return data


def bytes_of(data):
    return np.ascontiguousarray(data, dtype="<i2").tobytes()


def encode(block, data, key, pool):
    need(type(block) is int and 0 <= block < book.BLOCKS)
    check(data, data.shape[1], pool)
    raw = bytes_of(data)
    code = base64.b64encode(zlib.compress(raw, level=6)).decode("ascii")
    return dict(block=block, plan=key, shape=list(data.shape), layout=list(slow.Step._fields),
                order=[list(v) for v in KEYS], format=METHOD, pool=pool, sha256=digest(raw),
                payload=code)


def decode(obj, key, block, n, pool):
    need(2 <= n <= 384 and pool in (7, 12))
    need(set(obj) == {"block", "plan", "shape", "layout", "order", "format", "pool", "sha256", "payload"})
    need(obj["plan"] == key and obj["block"] == block and obj["pool"] == pool)
    need(obj["shape"] == [COUNT, n, 5, 14] and obj["format"] == METHOD)
    need(pack(obj["order"]) == pack(KEYS) and obj["layout"] == list(slow.Step._fields))
    need(type(obj["payload"]) is str and len(obj["payload"]) <= 6_000_000)
    size = COUNT*n*5*14*2
    dec = zlib.decompressobj()
    raw = dec.decompress(base64.b64decode(obj["payload"], validate=True), size+1)
    need(dec.eof and not dec.unused_data and not dec.unconsumed_tail)
    need(len(raw) == size and digest(raw) == obj["sha256"])
    values = np.frombuffer(raw, dtype="<i2").reshape(COUNT, n, 5, 14)
    check(values, n, pool)
    return values
