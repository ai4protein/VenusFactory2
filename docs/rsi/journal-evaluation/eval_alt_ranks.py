"""Reconstruct disclosed ranks using only standard Python and numerical inputs.

This implementation does not import the ranker, the previous study, the
primary evaluation, or the Scientist implementation.
"""

from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
import json


U = 1_000_000
D = 2304 * U
ARMS = ("matched", "reassigned", "absent")
REFERENCES = ("root", "audit", "margin", "joint", "method", "pair", "ridge", "no_return")
METRICS = ("mrr", "first", "five", "pairwise", "reverse")


def require(ok, detail):
    if not ok:
        raise ValueError("Reconstruction failed at " + detail)


def raw(data):
    return (json.dumps(data, allow_nan=False, sort_keys=True, separators=(",", ":")) + "\n").encode(
        "ascii"
    )


def sha(data):
    return sha256(raw(data)).hexdigest()


def identical(x, y, label):
    require(raw(x) == raw(y), label)


def ordered(scope, terminal):
    require(scope in (4, 5), "phase")
    for j in range(661):
        for side in range(2):
            for q in range(8 + side):
                if side == 1 and q == 4:
                    if j < 524 or scope == 4:
                        continue
                    label = "extra"
                elif j < 404:
                    label = "early"
                elif j < 500:
                    label = "teacher"
                elif j >= 524 and side == 1 and q > 4:
                    if not terminal:
                        continue
                    label = "test"
                else:
                    label = "support"
                yield label, (j, side, q)


def recover(material, public, scope, terminal):
    plan = material[0]["plan"]
    tags = material[2]
    expected = {}
    for phase, position in ordered(scope, terminal):
        expected.setdefault(phase, []).append(position)
    require(set(expected) == set(public), "stages")
    answer = {}
    seen = set()
    nonce = set()
    for key, addresses in expected.items():
        obj = public[key]
        require((obj["phase"], obj["plan"]) == (key, plan), "release identity")
        for index, line in zip(addresses, obj["rows"], strict=True):
            require(tuple(line[:3]) == index and len(line) == 5, "query address")
            c, salt = line[3:]
            require(all(type(v) is int for v in line[:4]) and 0 <= c < 12, "column range")
            require(sha(["linkage-scale", plan, *line]) == tags[index], "commitment")
            title = (index[0], index[1], c)
            require(title not in seen and salt not in nonce, "duplicate opening")
            answer[index] = c
            nonce.add(salt)
            seen.add(title)
    require(len(answer) == 10028 + 137 * (scope - 4) + 548 * int(terminal), "address count")
    return answer


@lru_cache(maxsize=256)
def average_rank(a, n, offset):
    # Here a is one-based, the rank of the first tied element.
    total = sum(F(1, t + offset) for t in range(a, a + n))
    return round(total * (U if offset == 0 else 10**12) / n)


def rank(v, i, offset=0):
    a = sorted(v, reverse=True).index(v[i]) + 1
    return average_rank(a, v.count(v[i]), offset)


def forecast(features, beta):
    require(len(features) == 12 and len(beta) == 12, "number of columns")
    columns = list(zip(*features, strict=True))
    rows = [columns[i] for i in (1, 3, 5, 6, 11, 0)]
    fused = tuple(sum(rank(v, i, 60) for v in rows) for i in range(12))
    conditional = tuple(sum(y * x for x, y in zip(r, beta, strict=True)) for r in features)
    return rows + [fused, conditional]


def evaluate(columns, actual):
    result = {k: [] for k in METRICS}
    require(len(columns) == len(actual) == len(set(actual)) == 4, "four headings")
    for m in range(8):
        vectors = [row[m] for row in columns]
        rows = []
        for q, x in enumerate(actual):
            v = vectors[q]
            other = [u for i, u in enumerate(v) if i != x]
            tied = 1 + other.count(v[x])
            ahead = sum(u > v[x] for u in other)

            def top(k):
                occupied = range(1 + ahead, 1 + ahead + tied)
                return round(F(U * sum(i <= k for i in occupied), tied))

            pair = sum(int(u < v[x]) * 2 + int(u == v[x]) for u in other)
            backward = [scores[x] for scores in vectors]
            rows.append(
                [rank(v, x), top(1), top(5), round(F(U * pair, 2 * len(other))), rank(backward, q)]
            )
        for name, seq in zip(METRICS, zip(*rows, strict=True), strict=True):
            result[name].append(seq)
    return result


def recompute(material, public, beta, scope, terminal=False):
    answer = recover(material, public, scope, terminal)
    matrices = material[1]
    groups = []
    additional = [] if scope == 5 else None
    test = {}
    for j in range(524 if terminal else 500, 661):
        if terminal:
            panels = [(1, 5)]
        else:
            panels = [(0, 0), (0, 4), (1, 0)] + ([(1, 5)] if j < 524 else [])
        costs = []
        for s, q in panels:
            observations = [answer[j, s, i] for i in range(q, q + 4)]
            scores = [forecast(matrices[j][s][i], beta) for i in range(q, q + 4)]
            costs.append(evaluate(scores, observations))
        if terminal:
            test[j] = costs[0]
            continue
        groups.append([j, [v["mrr"] for v in costs], [v["reverse"] for v in costs]])
        if j >= 524 and scope == 5:
            forecasts = forecast(matrices[j][1][4], beta)
            additional.append([j, [rank(v, answer[j, 1, 4]) for v in forecasts]])
    if terminal:
        return test
    return dict(plan=material[0]["plan"], scope=scope, observations=groups, last=additional)
