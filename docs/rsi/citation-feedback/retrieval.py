"""Conventional title retrievers and tied-rank outcomes. Purely numerical inputs."""

from functools import lru_cache
from fractions import Fraction as Q
from math import exp, fsum

from similarity import FEATURES, SCALE
from transport import need

COLUMNS = (1, 3, 5, 6, 11, 0)
NAMES = tuple(FEATURES[i] for i in COLUMNS) + ("fusion", "conditional")
RANGE = tuple(range(len(NAMES)))
SCORES = ("mrr", "first", "five", "pairwise", "reverse")
ITERATIONS = 200
PENALTY = 0.03
STEP = 0.30


def fit(matrices, keys, journals, steps=ITERATIONS):
    """Equal context-weight conditional logit with L2 penalty. Fit journals only."""
    need(len(journals) == len(set(journals)) > 0)
    inputs = []
    for j in journals:
        for article, targets in zip(matrices[j], keys[j], strict=True):
            need(len(article) == len(targets) == 8)
            for matrix, t in zip(article, targets, strict=True):
                need(0 <= t < len(matrix))
                rows = tuple(tuple(x / SCALE for x in row) for row in matrix)
                inputs.append((rows, rows[t]))
    d = len(FEATURES)
    coefficients = [0.0] * d
    for _ in range(steps):
        grad = [[] for _ in range(d)]
        for rows, truth in inputs:
            s = [exp(fsum(map(float.__mul__, v, coefficients))) for v in rows]
            z = fsum(s)
            for col, x, column in zip(grad, truth, zip(*rows, strict=True), strict=True):
                col.append(x - fsum(map(float.__mul__, s, column)) / z)
        for i, lst in enumerate(grad):
            coefficients[i] += STEP * (fsum(lst) / len(inputs) - PENALTY * coefficients[i])
    return tuple(round(x * SCALE) for x in coefficients)


@lru_cache(maxsize=16384)
def reciprocal(start, length, offset=0):
    return sum(Q(1, offset + r) for r in range(start, start + length)) / length


def fused(scores):
    """A column's contribution to reciprocal rank fusion, averaged across tie permutations."""
    order = sorted(range(len(scores)), key=scores.__getitem__, reverse=True)
    pos = 0
    result = [0] * len(order)
    while pos < len(order):
        end = pos + 1
        while end < len(order) and scores[order[end]] == scores[order[pos]]:
            end += 1
        value = round(10**12 * reciprocal(pos + 1, end - pos, 60))
        for k in order[pos:end]:
            result[k] = value
        pos = end
    return result


def forecasts(matrix, beta):
    vectors = [tuple(row[c] for row in matrix) for c in COLUMNS]
    vote = tuple(map(sum, zip(*(fused(v) for v in vectors), strict=True)))
    learned = tuple(sum(x * b for x, b in zip(row, beta, strict=True)) for row in matrix)
    return (*vectors, vote, learned)


def quality(scores, i):
    value = scores[i]
    higher = sum(x > value for x in scores)
    tied = scores.count(value)
    n = len(scores)
    need(n > 1 and 0 <= i < n)
    stats = (
        reciprocal(higher + 1, tied),
        Q(int(higher == 0), tied),
        Q(max(0, min(5 - higher, tied)), tied),
        Q(2 * (n - higher - tied) + tied - 1, 2 * (n - 1)),
    )
    return tuple(round(x * SCALE) for x in stats)


def panel(rows, truth, beta):
    need(len(rows) == len(set(truth)) == len(truth) == 4)
    need(len(set(map(len, rows))) == 1)
    maps = [forecasts(m, beta) for m in rows]
    stats = []
    for method in zip(*maps, strict=True):
        items = []
        for i, t in enumerate(truth):
            forward = quality(method[i], t)
            reverse = quality(tuple(col[t] for col in method), i)[0]
            items.append((*forward, reverse))
        stats.append(tuple(zip(*items, strict=True)))
    return tuple(zip(*stats, strict=True))


def outcomes(matrices, keys, beta):
    """By metric and journal, a panel holds one four-entry vector per method.

    Only positions present in the disclosed keys are read. If the B paper has
    four targets, even its other four feature matrices cannot affect any result.
    """
    data = {k: {} for k in SCORES}
    for j, papers in keys.items():
        panels = []
        need(len(papers) == 2 and len(papers[0]) == 8 and len(papers[1]) in (4, 8))
        for article, truth in zip(matrices[j], papers, strict=True):
            need(len(article) == 8 and len(set(truth)) == len(truth))
            for i in range(0, len(truth), 4):
                panels.append(panel(article[i : i + 4], truth[i : i + 4], beta))
        for name, values in zip(SCORES, zip(*panels, strict=True), strict=True):
            data[name][j] = values
    return data
