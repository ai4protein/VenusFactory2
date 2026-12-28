"""Offline adjustment of screening gains with delayed paired checks.

Each gain is the incumbent loss minus the alternative loss on two groups.
Both feasible alternatives are checked against the same pre-vote incumbent.
The caller owns group separation and the release of each follow-up.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction


def _validate(advance: int, restore: int | None, can_restore: bool) -> None:
    if (restore is not None) != can_restore:
        raise ValueError("Rollback evidence must match the pre-vote stack")
    gains = (advance, restore) if can_restore else (advance,)
    for gain in gains:
        if type(gain) is not int or not -28800 <= gain <= 28800:
            raise ValueError("Expected integer gains in [-28800, 28800]")


@dataclass(frozen=True, slots=True)
class History:
    """A closed sequence of offers with separate residuals for each action."""

    stack: tuple[int, ...] = field(default=(0,), init=False)
    _sums: tuple[int, int] = field(default=(0, 0), init=False, repr=False)
    _counts: tuple[int, int] = field(default=(0, 0), init=False, repr=False)

    @property
    def generation(self) -> int:
        return self._counts[0]

    @property
    def active(self) -> int:
        return self.stack[-1]

    @property
    def bias(self) -> tuple[Fraction, Fraction]:
        """Mean follow-up minus screening gain with one zero prior per action."""
        return (Fraction(self._sums[0], 1 + self._counts[0]),
                Fraction(self._sums[1], 1 + self._counts[1]))

    def begin(self, offer: int, advance: int, restore: int | None, *, mode: str) -> Ticket:
        """Commit the next vote using screening gains and previously closed evidence."""
        return Ticket(self, offer, advance, restore, mode)


@dataclass(frozen=True, slots=True)
class Ticket:
    """A fixed decision awaiting paired follow-up, including for rejected actions."""

    _parent: History
    _offer: int
    _advance: int
    _restore: int | None
    _mode: str
    scores: tuple[Fraction, Fraction | None] = field(init=False)
    action: str = field(init=False)
    stack: tuple[int, ...] = field(init=False)

    def __post_init__(self):
        if type(self._parent) is not History:
            raise ValueError("Expected a closed history")
        if (type(self._offer) is not int or self._offer != self._parent.generation + 1
                or self._offer > 3):
            raise ValueError("Expected the next offer from 1 through 3")
        if type(self._mode) is not str or self._mode not in ("raw", "learned"):
            raise ValueError("Unknown feedback mode")
        stack = self._parent.stack
        _validate(self._advance, self._restore, len(stack) > 1)
        a, r = self._parent.bias if self._mode == "learned" else (Fraction(), Fraction())
        accept = self._advance + a
        rollback = None if self._restore is None else self._restore + r
        if rollback is not None and rollback > 0 and rollback >= accept:
            action, stack = "rollback", stack[:-1]
        elif accept > 0:
            action, stack = "accept", stack + (self._offer,)
        else:
            action = "reject"
        object.__setattr__(self, "scores", (accept, rollback))
        object.__setattr__(self, "action", action)
        object.__setattr__(self, "stack", stack)

    def close(self, advance: int, restore: int | None) -> History:
        """Append residuals against the raw screening gains for all feasible actions."""
        _validate(advance, restore, len(self._parent.stack) > 1)
        a, r = self._parent._sums
        n, m = self._parent._counts
        a += advance - self._advance
        if restore is not None and self._restore is not None:
            r += restore - self._restore
            m += 1
        result = History()
        object.__setattr__(result, "stack", self.stack)
        object.__setattr__(result, "_sums", (a, r))
        object.__setattr__(result, "_counts", (n + 1, m))
        return result


def initial() -> History:
    """Program zero is the only installed version before the first offer."""
    return History()
