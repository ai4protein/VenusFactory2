"""Yield-matched historical choices, with integer centered rank associations."""

from itertools import combinations
from random import Random


_PAIRS = tuple(combinations(range(8), 2))


def _edit(history, weights, rng):
    credit = [0] * 6
    changed = 0
    for pool in history:
        scores = [sum(w * p for w, p in zip(weights, row[:6], strict=True)) for row in pool]
        order = sorted(range(8), key=scores.__getitem__, reverse=True)
        actual = tuple(sorted(order[:2]))
        labels = [row[6] for row in pool]
        hits = labels[actual[0]] + labels[actual[1]]
        chosen = actual
        if rng is not None:
            candidates = [(i, j) for i, j in _PAIRS if labels[i] + labels[j] == hits]
            chosen = rng.choice(candidates)
            changed += chosen != actual

        misses = sum(labels) - hits
        negatives = 2 - hits
        if not misses or not negatives:
            continue

        # On a set of size k with s positives, sum y*(r-mean(r))
        # equals sum (k*y-s)*r / k. Multiplying all credits by 360
        # clears every possible denominator 6*misses and 2*negatives.
        for i, row in enumerate(pool):
            if i in chosen:
                coefficient = (2 * labels[i] - hits) * (180 // negatives)
            else:
                coefficient = (6 * labels[i] - misses) * (60 // misses)
            for j in range(6):
                credit[j] += coefficient * row[j]

    support = [max(x, 0) for x in credit]
    total = sum(support)
    if total == 0:
        return list(weights), changed
    # A common denominator of twice the total gives integral remainders.
    allocations = [divmod(w * total + 120 * x, 2 * total)
                   for w, x in zip(weights, support, strict=True)]
    result = [whole for whole, remainder in allocations]
    spare = 120 - sum(result)
    priority = sorted(range(6), key=lambda j: (-allocations[j][1], j))
    for j in priority[:spare]:
        result[j] += 1
    return result, changed


def placebo(history, weights, seed):
    """Draw once per pool, including pools that cannot change the update."""
    return _edit(history, weights, Random(seed))


def observed(history, weights):
    """Use the actual parent choices without simulation."""
    return _edit(history, weights, None)[0]
