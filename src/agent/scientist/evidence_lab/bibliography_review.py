"""Run an offline Scientist review one matched reading block at a time.

The reviewer learns only from complete pairs. A trial can earn hits without
changing the incumbent. Even a declined offer requires its shadow measurements
before the next proposal. This object has no transport, registry or service
effects and handles one serialized sequence of anonymous retrieval comparisons.
"""
from __future__ import annotations

from dataclasses import dataclass
import re

from .sequential_review import Comparison, Ledger, Policy, Result, Review


# Common integer units per hit per hundred allocated reading slots. Every
# prespecified denominator in the variable-width study divides 100 * UNIT.
UNIT = 30240


def _identifier(key):
    if type(key) is not str or not re.fullmatch("[0-9a-f]{64}", key):
        raise ValueError("A case or program needs a SHA-256 identifier")


@dataclass(frozen=True, slots=True)
class Strategy:
    """The fingerprint covers the proposed retrieval program and review rule."""

    fingerprint: str
    rule: Policy

    def __post_init__(self):
        _identifier(self.fingerprint)
        if type(self.rule) is not Policy:
            raise ValueError("Invalid proposal policy")


@dataclass(frozen=True, slots=True)
class PairedHits:
    """Counts on exactly the same questions under a common allocation."""

    slots: int
    proposed: int
    incumbent: int

    def __post_init__(self):
        if (type(self.slots) is not int or self.slots <= 0 or (100 * UNIT) % self.slots
                or type(self.proposed) is not int or type(self.incumbent) is not int
                or not 0 <= self.proposed <= self.slots
                or not 0 <= self.incumbent <= self.slots):
            raise ValueError("Invalid hits or an unsupported reading budget")

    @property
    def gain(self) -> int:
        return (self.proposed - self.incumbent) * ((100 * UNIT) // self.slots)


@dataclass(frozen=True, slots=True)
class Vote:
    """Return the actual next assignment alongside the full review prefix."""

    review: Review
    next_stage: str
    assigned: str


@dataclass(frozen=True, slots=True)
class Outcome:
    """One completed opportunity. Missing and duplicate submissions have no votes."""

    case: str
    parent: str
    proposed: str | None
    installed: str
    status: str
    result: Result | None


class BibliographyReviewer:
    """One parent and at most one unresolved proposed replacement.

    The caller supplies unique case identifiers and the matched measurements
    in chronological order. Decisions are irreversible within an observation.
    On retention the candidate's review rule becomes the new prior, calibrated
    on earlier complete pairs and the just-completed pair. Otherwise the
    incumbent rule stays in place and learns from the new pair.
    """

    def __init__(self, initial: Strategy):
        if type(initial) is not Strategy:
            raise ValueError("Expected an initial strategy")
        self._current = initial
        self._ledger = Ledger(prior=initial.rule)
        self._known = {initial.fingerprint: initial.rule}
        self._outcomes: dict[str, Outcome] = {}
        self._pending: tuple[Strategy, Comparison, int] | None = None

    @property
    def incumbent(self) -> Strategy:
        return self._current

    @property
    def policy(self) -> Policy:
        """The fitted rule. No recalibration while an offer is pending."""
        if self._pending is not None:
            return self._ledger.current(self._pending[1]).policy
        return self._ledger.policy

    @property
    def outcomes(self) -> tuple[Outcome, ...]:
        return tuple(self._outcomes.values())

    @property
    def vote(self) -> Vote | None:
        if self._pending is None:
            return None
        _, key, _ = self._pending
        review = self._ledger.current(key)
        stage = ("trial", "monitor", "follow_up")[len(review.prefix)-1]
        assigned = key.proposal if all(review.votes) else key.parent
        return Vote(review, stage, assigned)

    def propose(self, case: str, parent: str, candidate: Strategy | None,
                preliminary: PairedHits | None = None) -> Vote | Outcome:
        """Reserve an opportunity. For a missing or identical candidate pass no hits."""
        _identifier(case)
        _identifier(parent)
        if self._pending is not None or case in self._outcomes:
            raise ValueError("Pending or repeated opportunity")
        if parent != self._current.fingerprint:
            raise ValueError("Obsolete parent")
        if candidate is not None:
            if type(candidate) is not Strategy:
                raise ValueError("Unknown strategy type")
            if self._known.get(candidate.fingerprint, candidate.rule) != candidate.rule:
                raise ValueError("The rule for a known version cannot change")
        if candidate is None or candidate.fingerprint == parent:
            if preliminary is not None:
                raise ValueError("No evidence on an unavailable offer")
            tag = "missing" if candidate is None else "duplicate"
            result = Outcome(case, parent, None if candidate is None else parent, parent, tag, None)
            self._outcomes[case] = result
            return result
        if type(preliminary) is not PairedHits:
            raise ValueError("Preliminary measurements required")
        key = Comparison(case, parent, candidate.fingerprint)
        self._ledger = self._ledger.start(key, preliminary.gain)
        self._pending = candidate, key, preliminary.slots
        self._known[candidate.fingerprint] = candidate.rule
        return self.vote

    def observe(self, case: str, stage: str, evidence: PairedHits) -> Vote | Outcome:
        """Supply trial, monitor or follow_up. Rule changes take effect next case."""
        _identifier(case)
        if self._pending is None or self._pending[1].case != case:
            raise ValueError("No corresponding offer in progress")
        candidate, key, slots = self._pending
        if type(evidence) is not PairedHits or evidence.slots != slots:
            raise ValueError("Stage budget changed")
        if type(stage) is not str:
            raise ValueError("Expected a stage name")
        updated = self._ledger.observe(key, stage, evidence.gain)
        if stage != "follow_up":
            self._ledger = updated
            return self.vote
        result = updated.completed[-1]
        if result.review.action == "retain":
            updated = updated.revise(candidate.rule, learn=True)
            self._current = candidate
        self._ledger = updated
        self._pending = None
        outcome = Outcome(case, key.parent, key.proposal, self._current.fingerprint,
                          result.review.action, result)
        self._outcomes[case] = outcome
        return outcome
