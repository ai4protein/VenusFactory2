"""Offline, paired evidence for an upgrade of a literature review rule."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from math import isqrt


_SCALE = 1_000_000


@dataclass(frozen=True, slots=True)
class Profile:
    """Four ordered leave-one-out SSE totals and the full-audit actions."""

    folds: tuple[int, int, int, int]
    actions: tuple[int, ...]

    def __post_init__(self):
        if (type(self.folds) is not tuple or len(self.folds) != 4
                or any(type(x) is not int or x < 0 for x in self.folds)):
            raise ValueError("Expected four nonnegative integer SSE totals")
        if (type(self.actions) is not tuple or not self.actions
                or any(type(x) is not int or not 0 <= x <= 2 for x in self.actions)):
            raise ValueError("Expected a nonempty tuple of actions 0, 1 or 2")


def _ratio(numerator: int, denominator: int) -> int:
    return round(Fraction(_SCALE * numerator, denominator))


def _root(numerator: int, denominator: int) -> int:
    """Nearest integer to sqrt(numerator / denominator), ties to even."""
    lower = isqrt(numerator // denominator)
    # Compare the radicand to the exact squared midpoint (lower + 1/2)^2.
    delta = 4 * numerator - denominator * (2 * lower + 1) ** 2
    return lower + int(delta > 0 or (delta == 0 and lower % 2))


def _compare(base: Profile, other: Profile, unit: int) -> tuple[int, ...]:
    n = len(base.actions)
    if len(other.actions) != n:
        raise ValueError("Profiles must cover the same ordered menus")
    diff = tuple(b - c for b, c in zip(base.folds, other.folds, strict=True))
    total = sum(diff)
    # For four paired reductions, sample variance divided by four is
    # (4 * sum(d^2) - sum(d)^2) / 48 before normalizing the SSE units.
    spread = 4 * sum(d * d for d in diff) - total * total
    changed = sum(a != b for a, b in zip(base.actions, other.actions, strict=True))
    extra_switches = base.actions.count(0) - other.actions.count(0)
    return (
        _ratio(total, 4 * unit),
        _root(_SCALE**2 * spread, 48 * unit**2),
        _ratio(sum(d > 0 for d in diff), 4),
        _ratio(changed, n),
        _ratio(extra_switches, n),
    )


def signal(base: Profile, offer: Profile, previous: Profile | None, unit: int) -> tuple[int, ...]:
    """Interleave offer and previous comparisons to the incumbent in millionths.

    Pairs give mean loss reduction, descriptive paired standard error, fraction
    of folds improved, fraction of changed actions, and change in switch rate.
    Missing previous versions contribute zero in all five positions. The
    caller must align fold and menu identities before constructing profiles.
    """
    if type(unit) is not int or unit <= 0:
        raise ValueError("Expected a positive integer SSE bound per fold")
    profiles = (base, offer) if previous is None else (base, offer, previous)
    for profile in profiles:
        if type(profile) is not Profile or max(profile.folds) > unit:
            raise ValueError("Expected a profile with every SSE at most unit")
    new = _compare(base, offer, unit)
    old = (0,) * 5 if previous is None else _compare(base, previous, unit)
    return tuple(x for pair in zip(new, old, strict=True) for x in pair)
