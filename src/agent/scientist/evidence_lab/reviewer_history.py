"""Immutable, offline version stack for a reviewer and its own upgrade gate."""

from __future__ import annotations

from dataclasses import dataclass

from .program_judge import Selector
from .review_allocation import free, scores


@dataclass(frozen=True, slots=True)
class Version:
    """Two bounded rules, installed and restored together."""

    review: Selector
    gate: Selector

    def __post_init__(self):
        if type(self.review) is not Selector or type(self.gate) is not Selector:
            raise ValueError("Expected review and gate selectors")


@dataclass(frozen=True, slots=True, init=False)
class History:
    """Current lineage only. A caller records the decisions of uninstalled offers."""

    _stack: tuple[Version, ...]

    def __init__(self, initial: Version):
        if type(initial) is not Version:
            raise ValueError("Expected an initial reviewer version")
        object.__setattr__(self, "_stack", (initial,))

    @property
    def current(self) -> Version:
        return self._stack[-1]

    @property
    def previous(self) -> Version | None:
        return self._stack[-2] if self.depth else None

    @property
    def depth(self) -> int:
        return len(self._stack) - 1

    def choose(self, offer: Version | None, features: tuple[int, ...]) -> str:
        """Use only the incumbent gate. Validate the signal even on no-ops.

        Keep wins zero ties. Distinct offers win positive ties with restore.
        An ancestor cannot be installed again while on the stack. If the
        offer equals the previous version, only a positive restore score
        returns to it. A deeper ancestor never permits a multi-level jump.
        """
        if offer is not None and type(offer) is not Version:
            raise ValueError("Expected a reviewer version or a missing offer")
        _, install, restore = scores(self.current.gate, features)
        if offer is None:
            return "failed"
        if offer == self.current:
            return "repeat"
        # Zero masks an unavailable action since keep has first priority.
        if offer in self._stack:
            install = 0
        if not self.depth:
            restore = 0
        return ("keep", "install", "restore")[free((0, install, restore))]

    def revise(self, offer: Version | None, features: tuple[int, ...]) -> History:
        """Apply one decision to a new branch. Only accepted offers are pushed."""
        move = self.choose(offer, features)
        stack = self._stack
        if move == "install":
            stack = stack + (offer,)
        elif move == "restore":
            stack = stack[:-1]
        result = History(stack[0])
        object.__setattr__(result, "_stack", stack)
        return result
