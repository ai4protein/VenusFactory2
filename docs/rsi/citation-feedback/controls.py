"""Locked conventional selectors. Fit auxiliary predictors only to the adaptation batches."""

from collections import defaultdict
from math import fsum

from retrieval import RANGE
from transport import need
from trial import INITIAL, UNIT, mean, predict

REFERENCE = ("root", "audit", "margin", "joint", "method", "pair", "ridge", "no_return")
ALL_RULES = (*REFERENCE, "keep", "install")


def inputs(q, k):
    return (
        1.0,
        *(a / UNIT for a in q.view(k)),
        *(float(q.methods[0] == m) for m in RANGE),
        *(float(q.methods[k] == m) for m in RANGE),
    )


def solve(X, y, w):
    """Ridge normal equations, penalty 0.02 on all columns including intercept."""
    z = fsum(w)
    cols = tuple(zip(*X, strict=True))
    rows = []
    for column in cols:
        weighted = [v * t / z for v, t in zip(column, w, strict=True)]
        row = [fsum(a * b for a, b in zip(weighted, x, strict=True)) for x in (*cols, y)]
        row[len(rows)] += 0.02
        rows.append(row)
    for i, pivot in enumerate(rows):
        h = pivot[i]
        need(h > 0.0)
        pivot[:] = [x / h for x in pivot]
        for k, row in enumerate(rows):
            if k != i:
                v = row[i]
                row[:] = [x - v * y for x, y in zip(row, pivot, strict=True)]
    return tuple(r[-1] for r in rows)


def estimates(training, channel):
    need(channel in ("aligned", "rotated"))
    X, y, w = [], [], []
    per_pair = defaultdict(list)
    global_values = defaultdict(list)
    for questions, true, false in training.batches:
        for q, Y in zip(questions, true if channel == "aligned" else false, strict=True):
            # Only the offered method, to get equal representation across methods.
            global_values[q.methods[1]].append(Y[1])
            for k in range(1, len(Y)):
                per_pair[(q.unit, q.methods[0], q.methods[k])].append(Y[k] - Y[0])
                X.append(inputs(q, k))
                y.append((Y[k] - Y[0]) / UNIT)
                w.append(1 / (len(Y) - 1))
    need(set(global_values) == set(RANGE) and len(set(map(len, global_values.values()))) == 1)
    by_method = tuple(mean(global_values[m]) for m in RANGE)
    units = defaultdict(list)
    for (_, a, b), scores in per_pair.items():
        units[(a, b)].append(mean(scores))
    return by_method, {k: mean(v) for k, v in units.items()}, solve(X, y, w)


def select(training, questions, channel="aligned"):
    prior, pair, beta = estimates(training, channel)
    bank = {k: {} for k in ALL_RULES}
    bank["root"] = predict(training.adapt(INITIAL, channel), questions)
    for j, qs in questions.items():
        table = {k: [] for k in ALL_RULES[1:]}
        for q in qs:
            base = q.methods[0]
            cells = [(0,) * 7]
            for k, target in enumerate(q.methods[1:], 1):
                a, d, s = q.view(k)[:3]
                ridge = round(UNIT * fsum(b * v for b, v in zip(beta, inputs(q, k), strict=True)))
                cells.append(
                    (
                        d,
                        d - s,
                        a + d,
                        prior[target] - prior[base],
                        pair.get((base, target), 0),
                        ridge,
                        d if k == 1 else -2 * UNIT,
                    )
                )
            for name, scores in zip(REFERENCE[1:], zip(*cells, strict=True), strict=True):
                table[name].append(scores.index(max(scores)))
            table["keep"].append(0)
            table["install"].append(1)
        for k, picks in table.items():
            bank[k][j] = tuple(picks)
    return bank
