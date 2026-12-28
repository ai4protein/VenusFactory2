"""Exact design audit for sampling two of eight items with positive tickets."""

from fractions import Fraction
from itertools import combinations
from random import Random


_PAIRS = tuple(combinations(range(8), 2))


def _masses(tickets):
    if len(tickets) != 8 or any(type(w) is not int or not 1 <= w <= 16 for w in tickets):
        raise ValueError("Expected eight integer ticket counts between 1 and 16")
    products = [tickets[i] * tickets[j] for i, j in _PAIRS]
    z = sum(products)
    return tuple(z + 84 * product for product in products)


def probabilities(tickets) -> tuple[Fraction, ...]:
    """First-order inclusion probabilities in the original item order."""
    weights = _masses(tickets)
    total = sum(weights)
    included = [0] * 8
    for (i, j), mass in zip(_PAIRS, weights, strict=True):
        included[i] += mass
        included[j] += mass
    return tuple(Fraction(n, total) for n in included)


def sample(tickets, seed: int) -> tuple[int, int]:
    """Take one integer draw in lexicographic pair order."""
    weights = _masses(tickets)
    draw = Random(seed).randrange(sum(weights))
    for pair, mass in zip(_PAIRS, weights, strict=True):
        if draw < mass:
            return pair
        draw -= mass
    raise AssertionError("Draw outside support")


def verify(tickets, proposed, incumbent, labels):
    """Enumerate the exact randomization distribution of the centered gain."""
    if len(labels) != 8 or any(type(y) is not int or y not in (0, 1) for y in labels):
        raise ValueError("Expected eight binary labels")
    for selected in (proposed, incumbent):
        if (len(selected) != 2 or any(type(i) is not int or not 0 <= i < 8 for i in selected)
                or selected[0] == selected[1]):
            raise ValueError("Each ranking must select two distinct indices in 0..7")
    truth = sum(labels[i] for i in proposed) - sum(labels[i] for i in incumbent)
    pi = probabilities(tickets)
    if sum(pi) != 2 or not all(0 < p < 1 for p in pi):
        raise AssertionError("Invalid inclusion probabilities")

    values = []
    for i, y in enumerate(labels):
        direction = int(i in proposed) - int(i in incumbent)
        values.append(direction * Fraction(2 * y - 1, 2) / pi[i])
    weights = _masses(tickets)
    estimates = [values[i] + values[j] for i, j in _PAIRS]
    total = sum(weights)
    mean = sum(m * x for m, x in zip(weights, estimates, strict=True)) / total
    if mean != truth:
        raise AssertionError("Expected gain does not match the full-label difference")
    variance = sum(m * (x - mean)**2 for m, x in zip(weights, estimates, strict=True)) / total
    return dict(truth=truth, mean=mean, variance=variance, pi=pi)
