"""Arithmetic for the post hoc forecast comparison. Inputs are integer sums."""
from __future__ import annotations

from itertools import permutations
from math import isclose, sqrt


PAIRS = (
    ("C", "D"), ("position", "D"), ("uniform", "D"),
    ("prefix", "J"), ("M", "J"), ("H", "J"),
    ("D", "E"), ("F", "E"), ("N", "E"),
)
GROUPS = ("shared.G1", *(f"{arm}.G{g}" for arm in ("paired", "displaced", "withheld", "swapped")
                         for g in range(4 if arm == "swapped" else 2, 6)))
STEPS = (
    *zip(GROUPS[:4], GROUPS[1:5]),
    *((g, "paired.G5") for g in ("shared.G1", "paired.G3", "displaced.G5", "withheld.G5", "swapped.G5")),
)
LEVEL = ("before", "after", "gain", "start_rmse", "move_rms", "alignment", "midpoint_gain")
DELTA = ("gain_change", "start_term", "size_term", "alignment_term")
BLOCKS = range(12)
MONTHS = range(22)
UNIT = 1_000_000


def require(ok, message="Inconsistent correction summary"):
    if not ok:
        raise ValueError(message)


def identifier(group, block):
    arm, generation = group.split(".G")
    return f"edition33-{block:02d}-{arm}-{generation}"


CASES = tuple(sorted(identifier(group, b) for b in BLOCKS for group in GROUPS))


def validate(n, x, y, movement):
    """x and y are squared errors before and after, on the same binary outcomes."""
    require(all(type(v) is int for v in (n, x, y, movement)) and n > 0)
    require(100*n <= x <= 980100*n and 100*n <= y <= 980100*n)
    require(0 <= movement <= 960400*n)
    twice = x-y+movement
    require(twice % 2 == 0 and twice**2 <= 4*x*movement, "Infeasible inner product")
    # Both residuals have the same sign on each binary outcome.
    require(x+y-movement >= 200*n, "Infeasible residual product")


def measures(n, x, y, movement, *, midpoint):
    validate(n, x, y, movement)
    scale = UNIT*n
    start = sqrt(x / scale)
    m = sqrt(movement / scale)
    gain = (x-y)/scale
    alignment = None if not movement else (x-y+movement)/(2*sqrt(x*movement))
    half = (2*(x-y)+movement)/(4*scale) if midpoint else None
    return (x/scale, y/scale, gain, start, m, alignment, half)


def gain(factors):
    start, size, alignment = factors
    return 2*start*size*alignment-size**2


def divide(change_from, change_to):
    """Compute average contributions over the six replacement orders."""
    old = change_from[3:6]
    new = change_to[3:6]
    difference = change_to[2]-change_from[2]
    if None in (*old, *new):
        return difference, None, None, None
    result = [0.0]*3
    for order in permutations(range(3)):
        current = list(old)
        for i in order:
            previous = gain(current)
            current[i] = new[i]
            result[i] += (gain(current)-previous)/6
    require(isclose(sum(result), difference, abs_tol=2e-14))
    return difference, *result
