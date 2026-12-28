"""Offline selection among four fixed programs on matched training episodes.

Each row holds four total losses for six targets, in units of 1/2400.
Later columns are retained for replay when their programs become eligible.
Only the incumbent, its immediate predecessor and the new program can compete.
"""
from __future__ import annotations

from dataclasses import dataclass, field


_Rows = tuple[tuple[int, ...], ...]
_MODES = ("cumulative", "recent", "point")


def _check_batch(batch: _Rows) -> None:
    if type(batch) is not tuple or len(batch) != 4:
        raise ValueError("Expected four episodes")
    for row in batch:
        if (type(row) is not tuple or len(row) != 4
                or any(type(x) is not int or not 0 <= x <= 14400 for x in row)):
            raise ValueError("Expected four integer losses in [0, 14400] per episode")


@dataclass(frozen=True, slots=True)
class Memory:
    """Immutable approval history for up to three successive submissions."""

    stack: tuple[int, ...] = field(default=(0,), init=False)
    action: str = field(default="start", init=False)
    _rows: _Rows = field(default=(), init=False, repr=False)

    @property
    def generation(self) -> int:
        return len(self._rows) // 4

    @property
    def active(self) -> int:
        return self.stack[-1]

    def after(self, batch: _Rows, *, mode: str) -> Memory:
        """Consume one batch, including on a rejection or rollback.

        Cumulative and point compare all completed episodes. Recent compares
        only this batch. Point alone skips the leave-one-episode-out check.
        """
        if self.generation >= 3:
            raise ValueError("All three programs have already been offered")
        if type(mode) is not str or mode not in _MODES:
            raise ValueError("Unknown approval mode")
        _check_batch(batch)
        rows = self._rows + batch
        evidence = batch if mode == "recent" else rows
        proposal = self.generation + 1
        candidates = (self.active,)
        if len(self.stack) > 1:
            candidates += (self.stack[-2],)
        # Stable minimum favors the incumbent, then its predecessor, on ties.
        best = min(candidates + (proposal,), key=lambda k: sum(row[k] for row in evidence))
        if best != self.active and mode != "point":
            gains = tuple(row[self.active] - row[best] for row in evidence)
            # Removing the largest gain leaves the smallest possible improvement.
            # A veto ends this round without trying the runner-up.
            if sum(gains) - max(gains) <= 0:
                best = self.active

        if best == self.active:
            stack, action = self.stack, "reject"
        elif best == proposal:
            stack, action = self.stack + (proposal,), "accept"
        else:
            stack, action = self.stack[:-1], "rollback"
        result = Memory()
        object.__setattr__(result, "stack", stack)
        object.__setattr__(result, "action", action)
        object.__setattr__(result, "_rows", rows)
        return result


def initial() -> Memory:
    """Start with program zero and an empty set of training episodes."""
    return Memory()
