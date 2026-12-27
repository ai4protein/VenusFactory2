"""Delayed, in-memory review of displaced Scientist rules for literature replay.

Call history.review(parent, proposal, action, observed) after an upper vote.
The returned choice fixes the active version before the follow-up is supplied.
Only choice.finish(follow_up) makes the new observation available to later
choices. The caller selects the next parent, which may be the active version
for a sequential replay or the recorded one in a fixed-parent comparison.

All identifiers are opaque version digests. Nothing is imported from a proposal.
No rule, service state or file is modified.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction
import re


POLICIES = ("never", "always", "current", "history", "reversed")
_ZERO = Fraction()


def _sign(x: Fraction) -> int:
    return (x > 0) - (x < 0)


def _value(x: Fraction) -> None:
    if type(x) is not Fraction:
        raise TypeError("expected an exact gain difference")


def _version(key: str) -> None:
    if type(key) is not str or not re.fullmatch("[0-9a-f]{64}", key):
        raise ValueError("expected a lowercase version digest")


@dataclass(frozen=True, slots=True)
class Observation:
    """One matched shadow choice made before observing the follow-up."""

    monitor: Fraction
    restore: bool
    audit: Fraction

    @property
    def regret(self) -> Fraction:
        return max(_ZERO, self.audit) - (not self.restore) * self.audit


@dataclass(frozen=True, slots=True)
class Monitor:
    """Persistent across one sequence, independent of proposal generation."""

    policy: str
    history: tuple[Observation, ...] = field(default=(), init=False)

    def __post_init__(self):
        if type(self.policy) is not str or self.policy not in POLICIES:
            raise ValueError("unknown review policy")

    def review(self, parent: str, proposal: str | None, action: str, observed: Fraction) -> Review:
        return Review(self, parent, proposal, action, observed)


@dataclass(frozen=True, slots=True)
class Review:
    prior: Monitor
    parent: str
    proposal: str | None
    action: str
    observed: Fraction
    support: int = field(init=False)
    evidence: Fraction = field(init=False)
    restore: bool = field(init=False)

    def __post_init__(self):
        if type(self.prior) is not Monitor:
            raise TypeError("monitor required")
        _version(self.parent)
        _value(self.observed)
        if type(self.action) is not str or self.action not in ("R", "W", "A", "F"):
            raise ValueError("invalid upper decision")
        if (self.action == "F") != (self.proposal is None):
            raise ValueError("missing proposal must match failed delivery")
        if self.proposal is not None:
            _version(self.proposal)
        if not self.distinct and self.observed:
            raise ValueError("missing or identical proposal must have zero gain")
        matched = [h.audit for h in self.prior.history
                   if _sign(h.monitor) == _sign(self.observed)]
        past = sum(matched, _ZERO)
        policy = self.prior.policy
        adjusted = self.observed + {"history": past, "reversed": -past}.get(policy, _ZERO)
        restore = policy == "always" or (policy != "never" and adjusted < 0)
        object.__setattr__(self, "support", len(matched))
        object.__setattr__(self, "evidence", adjusted)
        object.__setattr__(self, "restore", self.distinct and restore)

    @property
    def distinct(self) -> bool:
        return self.proposal is not None and self.proposal != self.parent

    @property
    def installed(self) -> str:
        if self.action == "A" and self.proposal is not None:
            return self.proposal
        return self.parent

    @property
    def restored(self) -> bool:
        """Actual return to the parent, excluding purely shadow choices."""
        return self.action == "A" and self.restore

    @property
    def active(self) -> str:
        return self.parent if self.restored else self.installed

    def finish(self, follow_up: Fraction) -> Monitor:
        _value(follow_up)
        if not self.distinct:
            if follow_up:
                raise ValueError("missing or identical proposal changed follow-up")
            return self.prior
        note = Observation(self.observed, self.restore, follow_up)
        result = Monitor(self.prior.policy)
        object.__setattr__(result, "history", self.prior.history + (note,))
        return result
