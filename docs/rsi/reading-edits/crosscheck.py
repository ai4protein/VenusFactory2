"""Exact reference for two reading positions and one update of the rank weights."""

from fractions import Fraction
from random import Random


def pick(matrix, weights):
    """Return the two highest scoring row indices in decreasing score order."""
    scores = [sum(x * w for x, w in zip(row, weights, strict=True)) for row in matrix]
    return sorted(range(len(scores)), key=lambda i: (-scores[i], i))[:2]


def revise(history, weights, mode="self", seed=None):
    """Update a fixed parent from all prior pools, rounding only the final quotas."""
    if mode not in ("self", "permuted"):
        raise ValueError("Unknown feedback mode")
    rng = Random(seed) if mode == "permuted" else None
    credit = [Fraction() for _ in weights]
    for pool in history:
        matrix = [row[:-1] for row in pool]
        labels = [row[-1] for row in pool]
        selected = sorted(pick(matrix, weights))
        outside = [i for i in range(len(pool)) if i not in selected]
        if rng is not None:
            for indices in (selected, outside):
                values = [labels[i] for i in indices]
                rng.shuffle(values)
                for i, label in zip(indices, values, strict=True):
                    labels[i] = label

        missed = [i for i in outside if labels[i] == 1]
        wrong = [i for i in selected if labels[i] == 0]
        if not missed or not wrong:
            continue

        def mean(indices, j):
            return Fraction(sum(matrix[i][j] for i in indices), len(indices))

        for j in range(len(weights)):
            credit[j] += (mean(missed, j) - mean(outside, j)
                          - mean(wrong, j) + mean(selected, j))

    positive = [max(Fraction(), x) for x in credit]
    total = sum(positive)
    if not total:
        return list(weights)
    quotas = [Fraction(w, 2) + 60 * x / total
              for w, x in zip(weights, positive, strict=True)]
    result = [int(q) for q in quotas]
    order = sorted(range(len(result)), key=lambda j: (result[j] - quotas[j], j))
    for j in order[:120 - sum(result)]:
        result[j] += 1
    return result
