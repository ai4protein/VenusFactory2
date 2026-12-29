"""Offline review with exact counts of keep, install and restore actions.

Only scores() converts units. Both allocators maximize integer rewards, so
an oracle may supply exact negative losses without clipping or rounding.
"""

from __future__ import annotations

from fractions import Fraction
from itertools import product

from .offline_replay import _evaluate
from .program_judge import FIELDS, Selector, _SCALE


Triple = tuple[int, int, int]


def scores(rule: Selector, features: tuple[int, ...]) -> Triple:
    """Expose the three signed millionth scores used by Selector.choose."""
    if type(rule) is not Selector:
        raise ValueError("Expected a validated review selector")
    if (type(features) is not tuple or len(features) != len(FIELDS)
            or any(type(x) is not int or abs(x) > _SCALE for x in features)):
        raise ValueError("Expected ten signed millionths")
    values = {k: Fraction(x, _SCALE) for k, x in zip(FIELDS, features, strict=True)}

    def rounded(tree):
        return round(_SCALE * max(-1, min(1, _evaluate(tree, values))))

    return 0, rounded(rule.install), rounded(rule.restore)


def _triple(values):
    if type(values) is not tuple or len(values) != 3 or any(type(x) is not int for x in values):
        raise ValueError("Expected a tuple of three integers")


def free(values: Triple) -> int:
    """Choose the largest reward, preferring keep, then install, then restore."""
    _triple(values)
    return values.index(max(values))


def assign(rows: list[Triple] | tuple[Triple, ...], quotas: Triple) -> tuple[int, ...]:
    """Maximize total reward under exact quotas for 1 to 27 ordered cases.

    Return the lexicographically first optimal action vector in input order.
    A quota is mandatory even when all its remaining rewards are negative.
    """
    if type(rows) not in (list, tuple) or not 1 <= len(rows) <= 27:
        raise ValueError("Expected one to 27 cases")
    _triple(quotas)
    if min(quotas) < 0 or sum(quotas) != len(rows):
        raise ValueError("Nonnegative quotas must sum to the case count")
    for row in rows:
        _triple(row)

    # A remaining quota triple determines the suffix of rows to solve.
    # product visits every smaller subproblem first, at most 10**3 states.
    solutions = {(0, 0, 0): (0, ())}
    for remaining in product(*(range(q + 1) for q in quotas)):
        if not any(remaining):
            continue
        row = rows[len(rows) - sum(remaining)]
        best = None
        for action, count in enumerate(remaining):
            if not count:
                continue
            rest = remaining[:action] + (count - 1,) + remaining[action + 1:]
            reward, suffix = solutions[rest]
            score = row[action] + reward
            # Earlier actions win ties, and each suffix already minimizes ties.
            if best is None or score > best[0]:
                best = score, (action,) + suffix
        solutions[remaining] = best
    return solutions[quotas][1]
