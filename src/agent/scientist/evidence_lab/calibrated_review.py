"""Offline comparison of decision programs after a common calibration opportunity.

Calibration records are completed before scoring. Every hybrid program builds
its own history. A refusal still has a recorded trial difference and an audit
difference, available from matched evaluation of both retrieval estimates.
These decisions cannot alter the production registry.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from .offline_replay import Rule, State, _positive
from .paired_review import (
    COMBINATIONS, UNCHANGED, Choice, Evidence, Observation, Review, _select_evidence, combine,
)


@dataclass(frozen=True, slots=True)
class Panel:
    period: int
    support: tuple[tuple[Observation, ...], ...]
    targets: tuple[Observation, ...]

    def __post_init__(self):
        if type(self.period) is not int or self.period < 1:
            raise ValueError("Expected positive release period")
        if type(self.support) is not tuple or not 1 <= len(self.support) <= 32:
            raise ValueError("Expected one or more calibration sequences")
        if type(self.targets) is not tuple or not 1 <= len(self.targets) <= 2048:
            raise ValueError("Expected a bounded scoring set")
        for items in self.support:
            if type(items) is not tuple or not 1 <= len(items) <= 32:
                raise ValueError("Invalid calibration sequence")
        if any(type(x) is not Observation for items in (*self.support, self.targets) for x in items):
            raise ValueError("Incomplete observations")
        if len(self.keys()) != len(self.targets) + sum(map(len, self.support)):
            raise ValueError("A case appeared twice")

    def keys(self) -> frozenset[str]:
        return frozenset(x.key for cases in (*self.support, self.targets) for x in cases)


def calibrate(rule: Rule, examples: tuple[Observation, ...]) -> State:
    """Replay a short, ordered sequence with complete counterfactual outcomes."""
    if (type(rule) is not Rule or type(examples) is not tuple or len(examples) > 32
            or any(type(x) is not Observation for x in examples)
            or len({x.key for x in examples}) != len(examples)):
        raise ValueError("Invalid calibration")
    state = State(rule)
    for item in examples:
        step = state.begin((item.signals,))
        state = step.trial((item.trial,)).finish((item.audit,))
    return state


def votes(rule: Rule, panel: Panel, *, cold: bool = False,
          history_rule: Rule | None = None) -> tuple[tuple[Choice, ...], ...]:
    """One prediction per support set and target. No target updates the state."""
    if (type(rule) is not Rule or type(panel) is not Panel or type(cold) is not bool
            or (history_rule is not None and (cold or type(history_rule) is not Rule))):
        raise ValueError("Invalid vote request")
    results = []
    for support in ((),) if cold else panel.support:
        state = calibrate(history_rule or rule, support)
        row = []
        for case in panel.targets:
            x, y = case.signals
            enter = _positive(rule.entry, state.history, x, y)
            keep = _positive(rule.keep, state.history, x, y, case.trial)
            row.append(Choice(enter, keep))
        results.append(tuple(row))
    return tuple(results)


def returns(choice: Choice, item: Observation) -> tuple[Fraction, Fraction]:
    """Two-window gain versus refusal and common forced audit gain."""
    forced = item.audit if choice.keep else Fraction()
    return ((item.trial + forced) / 2 if choice.entry else Fraction(), forced)


def assess(active: Rule, candidate: Rule, panels: tuple[Panel, ...]) -> Review:
    """A replacement can change earlier actions and hence later memory.

    Splicing two saved votes would ignore this effect. Instead each of
    the four rule combinations gets its own replay of the same evidence.
    """
    if type(panels) is not tuple or not 1 <= len(panels) <= 32:
        raise ValueError("Expected completed approvals")
    used = set()
    last = 0
    for panel in panels:
        if type(panel) is not Panel or panel.period <= last or used & panel.keys():
            raise ValueError("Repeated or unordered approvals")
        used.update(panel.keys())
        last = panel.period

    def score(mask):
        program = combine(active, candidate, mask)
        path, forced = [], []
        for panel in panels:
            n = len(panel.targets)
            for decisions in votes(program, panel):
                values = [returns(v, item) for v, item in zip(decisions, panel.targets, strict=True)]
                path.append(sum(x for x, _ in values) / n)
                forced.append(sum(y for _, y in values) / n)
        return Evidence(mask, tuple(path), tuple(forced))

    return _select_evidence(tuple(map(score, COMBINATIONS)), sum(len(p.targets) for p in panels))


@dataclass(frozen=True, slots=True)
class Ruling:
    decision: str
    submitted: Rule
    approved: Rule
    reversal: Review | None
    challenge: Review | None


@dataclass(frozen=True, slots=True, init=False)
class Series:
    """Only an explicitly submitted program can be assessed on a later panel."""

    active: Rule
    previous: Rule | None
    used: frozenset[str]
    receipts: tuple[Ruling, ...]
    reviews: tuple[Panel, ...]
    installed: int

    def __init__(self, rule: Rule):
        if type(rule) is not Rule:
            raise ValueError("Expected an initial rule")
        object.__setattr__(self, "active", rule)
        object.__setattr__(self, "previous", None)
        object.__setattr__(self, "used", frozenset())
        object.__setattr__(self, "receipts", ())
        object.__setattr__(self, "reviews", ())
        object.__setattr__(self, "installed", 0)

    def submit(self, rule: Rule, training: Panel) -> Submission:
        return Submission(self, rule, training)

    def evaluate(self, rule: Rule, panel: Panel, **options):
        if (type(panel) is not Panel or self.used & panel.keys()
                or (self.reviews and panel.period <= self.reviews[-1].period)):
            raise ValueError("Evaluation must use new cases from a later period")
        return votes(rule, panel, **options)


@dataclass(frozen=True, slots=True)
class Submission:
    parent: Series
    rule: Rule
    training: Panel

    def __post_init__(self):
        if type(self.parent) is not Series or type(self.rule) is not Rule or type(self.training) is not Panel:
            raise ValueError("Incomplete submission")
        if len(self.parent.reviews) >= 32:
            raise ValueError("Series capacity exceeded")
        if (self.parent.used & self.training.keys()
                or (self.parent.reviews and self.training.period <= self.parent.reviews[-1].period)):
            raise ValueError("Training must use fresh cases")

    def resolve(self, review: Panel) -> Series:
        previous = self.parent
        used = previous.used | self.training.keys()
        if type(review) is not Panel or review.period <= self.training.period or review.keys() & used:
            raise ValueError("Approval must use later, disjoint cases")
        panels = previous.reviews + (review,)
        active = previous.active
        old = previous.previous
        installed = previous.installed
        reversal = challenge = None
        if old is not None:
            reversal = assess(active, old, panels[installed:])
            if reversal.selected != UNCHANGED:
                active = combine(active, old, reversal.selected)
                if active == old:
                    old = None
                installed = len(panels)
        if active != previous.active:
            decision = "revert"
        else:
            challenge = assess(active, self.rule, (review,))
            active = combine(active, self.rule, challenge.selected)
            decision = "reject" if active == previous.active else "revise"
            if decision == "revise":
                old, installed = previous.active, len(panels)
        event = Ruling(decision, self.rule, active, reversal, challenge)
        result = Series(active)
        object.__setattr__(result, "previous", old)
        object.__setattr__(result, "installed", installed)
        object.__setattr__(result, "used", used | review.keys())
        object.__setattr__(result, "reviews", panels)
        object.__setattr__(result, "receipts", previous.receipts + (event,))
        return result
