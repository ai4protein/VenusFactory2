"""Cross-fitted, exploratory diagnostics on the prior calibration slice only."""
from collections import defaultdict
from dataclasses import dataclass
from math import sqrt
from pathlib import Path
from statistics import mean, variance
import json
import sys


ARMS = ("paired", "mixed", "pooled")
BRANCHES = ("reject", "accept", "rollback")
PATHS = tuple(range(1, 13))
TRIPLES = tuple(range(10))


def sign(value):
    return (value > 0) - (value < 0)


def gain(branch, x, y, z):
    if branch == "reject":
        return y + (z if x + y > 0 else 0)
    return -z if branch == "accept" else z


@dataclass(frozen=True)
class Context:
    branch: str
    h: int
    x: float
    y: float

    def keys(self, spec):
        mask, dh, dx, _, _, backoff = spec
        h, x, y = self.h, self.x, self.y
        values = (sign(h), min(5, abs(h) // dh), sign(x), min(5, abs(x) // dx),
                  sign(y), min(5, abs(y) // dx), sign(x + y))
        key = tuple(v for j, v in enumerate(values) if mask & (1 << j))
        yield key
        if backoff:
            for size in reversed(range(len(key))):
                yield key[:size]


def context(h, x, y):
    if x <= 0:
        return Context("reject", h, x, 0)
    return Context("accept" if x + y > 0 else "rollback", h, x, y)


def series(data):
    if set(data) != {"parent", *ARMS}:
        raise ValueError("Unexpected condition")
    for by_packet in data.values():
        if set(by_packet) != {str(i) for i in range(1, 25)}:
            raise ValueError("Only calibration packets allowed")
        for v in by_packet.values():
            if len(v) != 50 or any(type(x) is not int for x in v):
                raise ValueError("Only 50 integer costs allowed")
    for path in PATHS:
        for i in range(6):
            packet = str(path + 12 * (i // 3))
            base, offer = data["parent"][packet], data[ARMS[i % 3]][packet]
            yield path, i, [(a - b) / 160 for a, b in zip(base, offer)]


def stability(pairs):
    a, b = zip(*pairs)
    ma, mb = mean(a), mean(b)
    return dict(pairs=len(a), alike=sum(x*y > 0 for x, y in pairs),
                opposed=sum(x*y < 0 for x, y in pairs), zero=sum(x*y == 0 for x, y in pairs),
                half_msd=mean((x-y)**2 for x, y in pairs) / 2,
                covariance=mean((x-ma)*(y-mb) for x, y in pairs))


def prepare(data):
    rows, pairs = {}, defaultdict(list)
    for p, i, values in series(data):
        h = round(mean(values[:20]))
        pairs["prior"].append((mean(values[:20:2]), mean(values[1:20:2])))
        for t in TRIPLES:
            x, y, z = values[20 + 3*t:23 + 3*t]
            c = context(h, x, y)
            rows[p, t, i] = (c, y, z, gain(c.branch, x, y, z))
        for start in range(20, 50, 5):
            x, y1, z1, y2, z2 = values[start:start+5]
            b = context(h, x, y1).branch
            pairs[b].append((gain(b, x, y1, z1), gain(b, x, y2, z2)))
    return rows, {b: stability(v) for b, v in pairs.items()}


def rotate(items, omit):
    left = [x for x in items if x != omit]
    return dict(zip(left, left[1:] + left[:1]))


def train_fold(rows, p, t):
    paths, blocks = rotate(PATHS, p), rotate(TRIPLES, t)
    training = {b: [] for b in BRANCHES}
    for q, other in paths.items():
        for j, displaced in blocks.items():
            for i in range(6):
                c, _, _, actual = rows[q, j, i]
                _, y, z, _ = rows[other, displaced, i]
                training[c.branch].append((c, actual, gain(c.branch, c.x, y, z)))
    return training


def decision_table(spec, train):
    cells = defaultdict(lambda: [0, 0, 0, 0])
    for c, observed, displaced in train:
        for key in c.keys(spec):
            stats = cells[key]
            stats[0] += 1
            stats[1] += observed
            stats[2] += displaced
            stats[3] += 100 * sign(c.h)
    return cells


def variants(c, spec, table):
    n, threshold = spec[3:5]
    candidates = [table[k] for k in c.keys(spec) if k in table]
    for n_req, label in [(n, "original"), (1, "minimal")]:
        first = next((row for row in candidates if row[0] >= n_req), None)
        valid = first is not None
        estimates = [first[j] / first[0] for j in range(1, 4)] if valid else [0]*3
        for suffix, cutoff in [("", threshold), ("_zero", 0)]:
            yield label + suffix, estimates[0], valid, estimates[0] > cutoff
            if label == "original":
                yield "rotate" + suffix, estimates[1], valid, estimates[1] > cutoff
                planted = 100 if valid else 0
                yield "constant" + suffix, planted, valid, planted > cutoff
                yield "signed" + suffix, estimates[2], valid, estimates[2] > cutoff


def references(c, train):
    avg = mean(a for _, a, _ in train) if train else 0
    peers = [a for v, a, _ in train if sign(v.h) == sign(c.h)]
    smooth = (sum(peers) + 20 * avg) / (len(peers) + 20)
    score = c.x + 20*c.h + c.y
    change = score <= 0 if c.branch == "accept" else score > 0
    yield "unchanged", 0, True, False
    yield "branch", avg, bool(train), avg > 0
    yield "sign", smooth, bool(train), smooth > 0
    yield "prior20", None, True, change

def dependence(gains):
    paths = [mean(gains[p, t, i] for t in TRIPLES for i in range(6)) / 200 for p in PATHS]
    groups = [mean(gains[p, t, i] for p in PATHS for i in range(6)) / 200 for t in TRIPLES]
    mu = mean(paths)
    se = sqrt(variance(paths) / 12 + variance(groups) / 10)
    k, m = sum(x != 0 for x in paths), sum(x != 0 for x in groups)
    floor = sqrt((12-k)/(11*k) + (10-m)/(9*m)) if k and m else None

    def deletion(values):
        without = [(sum(values) - v) / (len(values) - 1) for v in values]
        return [min(without), max(without)]

    return dict(saving_pp=mu, lower_pp=mu-4*se, se=se, paths=k, triples=m,
                upper_on_lower_pp=None if floor is None else mu-4*abs(mu)*floor,
                omit_path=deletion(paths), omit_triple=deletion(groups))


def summarize(rows, predictions, method):
    if rows.keys() != predictions.keys():
        raise ValueError("Incomplete predictions")
    fake = method.startswith(("constant", "signed"))
    gains, groups = {}, defaultdict(list)
    for idx, (estimate, supported, change) in predictions.items():
        c, _, _, benefit = rows[idx]
        if fake:
            benefit = 100 if method.startswith("constant") else 100*sign(c.h)
        gains[idx] = benefit if change else 0
        groups[c.branch].append((idx, supported, change, benefit, estimate))
    stats = {}
    for b, values in groups.items():
        eligible = [p for p in values if p[1]]
        active = [(idx, v) for idx, _, yes, v, _ in values if yes]
        total = sum(v for _, v in active)
        random = len(active) * mean(v for _, _, _, v, _ in values)
        errors = [(v - e)**2 for _, _, _, v, e in values if e is not None]
        stats[b] = dict(n=len(values), support=len(eligible), switches=len(active),
                        active_paths=len({idx[0] for idx, _ in active}), sum_bp=total,
                        unrelated_bp=random, excess_bp=total-random,
                        mse_bp2=mean(errors) if errors else None)
    if fake:
        return dict(artificial=True, branches=stats)
    return dict(artificial=False, branches=stats, **dependence(gains))


def evaluate(data, learners):
    rows, repeated = prepare(data)
    predictions = defaultdict(dict)
    for p in PATHS:
        for t in TRIPLES:
            train = train_fold(rows, p, t)
            for i in range(6):
                idx = p, t, i
                c = rows[idx][0]
                for name, *record in references(c, train[c.branch]):
                    predictions[name][idx] = record
            for gen, learner in enumerate(learners[str(p)], 1):
                tables = {b: decision_table(learner[b], train[b]) for b in BRANCHES}
                for i in range(6):
                    idx = p, t, i
                    c = rows[idx][0]
                    for name, *record in variants(c, learner[c.branch], tables[c.branch]):
                        predictions[f"{name}/G{gen}"][idx] = record
    return dict(stability=repeated, methods={
        k: summarize(rows, pred, k) for k, pred in predictions.items()})


def run(data):
    if set(data) != {"learners", "topics", "evidence"}:
        raise ValueError("Unexpected input")
    learners = data["learners"]
    if set(learners) != set(map(str, PATHS)) or any(len(v) != 5 for v in learners.values()):
        raise ValueError("Require all paths and generations")
    return {k: evaluate(data[k], learners) for k in ["topics", "evidence"]}


if __name__ == "__main__":
    result = run(json.loads(Path(sys.argv[1]).read_bytes()))
    print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))
