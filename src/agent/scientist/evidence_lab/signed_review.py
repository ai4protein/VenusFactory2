"""Fit offline decisions to completed, matched first-choice comparisons.

One observation represents a new opportunity with two methods, a trial
and a later audit. Both differences must be observed even after rejection.
The series tracks cumulative training separately from approval data.
No registry, model calls or active service changes occur here.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from itertools import product

from .offline_replay import Rule, State
from .paired_review import Observation, Pending, Supervisor


SIGNS = (-1, 0, 1)


def _branch(field, lookup):
    """Compile a three-way sign decision into the bounded expression language."""
    negative, tied, positive = (lookup(k) for k in SIGNS)
    if negative == tied == positive:
        return tied
    return ["ifpos", field, positive, ["ifpos", ["sub", 0, field], negative, tied]]


def _compile(entry, keep):
    return Rule({
        "entry": _branch("u", lambda s: int(entry[s])),
        "keep": _branch("prefix_delta", lambda s: _branch(
            "trial_delta", lambda t: int(keep[s, t]))),
    })


# This is only the reference for the signed comparison experiment.
REFERENCE = _compile({s: s > 0 for s in SIGNS},
                     {(s, t): t >= 0 for s in SIGNS for t in SIGNS})


def _votes(rule):
    # Empty within-offer history. A tie after two misses must be equivalent
    # to a tie after two hits to be represented in the smaller sign table.
    enter, keep = {}, {}
    for a, b in product((0, 1), repeat=2):
        s = a - b
        step = State(rule).begin(((Fraction(a), Fraction(-b)),))
        vote = step.admit[0]
        if enter.setdefault(s, vote) != vote:
            raise ValueError("Entry uses information beyond the observed sign")
        for t in SIGNS:
            vote = step.trial((Fraction(t),)).forced[0]
            if keep.setdefault((s, t), vote) != vote:
                raise ValueError("Retention uses information beyond the observed signs")
    return enter, keep


def _check(row):
    if (type(row) is not Observation or row.signals[0] not in (0, 1)
            or row.signals[1] not in (-1, 0) or row.trial not in SIGNS or row.audit not in SIGNS):
        raise ValueError("Expected (candidate hit, negative incumbent hit) and two hit differences")


def _propose(parent: Supervisor, training: tuple[Observation, ...], *, submitted: int,
            freeze_keep: bool = False) -> Pending:
    """Fit retention first, then entry under that retention rule.

    A zero estimated advantage leaves the parent's decision intact. Scores
    are conditional totals with equal weight per observed opportunity. The
    independent review, not these in-sample totals, decides adoption.
    """
    if (type(parent) is not Supervisor or type(freeze_keep) is not bool
            or type(training) is not tuple or not 1 <= len(training) <= 8192):
        raise ValueError("Expected a supervisor and a nonempty completed training tuple")
    keys = set()
    review = {item.key for _, block in parent.batches for item in block}
    future = {(s, t): 0 for s in SIGNS for t in SIGNS}
    for row in training:
        _check(row)
        if row.key in keys or row.key in review:
            raise ValueError("Duplicate training case or reused approval case")
        keys.add(row.key)
        future[int(sum(row.signals)), int(row.trial)] += int(row.audit)
    if not parent.development <= keys:
        raise ValueError("Missing previously declared training cases")

    enter, keep = _votes(parent.active)
    if not freeze_keep:
        for cell, total in future.items():
            if total:
                keep[cell] = total > 0

    value = {s: 0 for s in SIGNS}
    for row in training:
        s, t = int(sum(row.signals)), int(row.trial)
        value[s] += t + int(row.audit) * keep[s, t]
    for s, total in value.items():
        if total:
            enter[s] = total > 0
    rule = _compile(enter, keep)
    if freeze_keep:
        rule = Rule({"entry": rule.to_data()["entry"], "keep": parent.active.to_data()["keep"]})
    return parent.nominate(rule, submitted=submitted, training=frozenset(keys))


@dataclass(frozen=True, slots=True, init=False)
class Series:
    """One aligned or control lineage. Supply only newly released training rows."""

    supervisor: Supervisor
    training: tuple[Observation, ...]
    freeze_keep: bool

    def __init__(self, *, freeze_keep: bool = False):
        if type(freeze_keep) is not bool:
            raise ValueError("A binary retention control is required")
        object.__setattr__(self, "supervisor", Supervisor(REFERENCE))
        object.__setattr__(self, "training", ())
        object.__setattr__(self, "freeze_keep", freeze_keep)

    def offer(self, fresh: tuple[Observation, ...], *, submitted: int) -> _Offer:
        if type(fresh) is not tuple or not fresh or len(fresh) + len(self.training) > 8192:
            raise ValueError("Expected a new batch within the series limit")
        training = self.training + fresh
        pending = _propose(self.supervisor, training, submitted=submitted, freeze_keep=self.freeze_keep)
        return _Offer(pending, training, self.freeze_keep)


@dataclass(frozen=True, slots=True)
class _Offer:
    pending: Pending
    training: tuple[Observation, ...]
    freeze_keep: bool

    def resolve(self, review: tuple[Observation, ...], *, opened: int,
                closed: int, before: int) -> Series:
        if type(review) is not tuple or not 1 <= len(review) <= 8192:
            raise ValueError("Expected fresh paired observations")
        for item in review:
            _check(item)
        parent = self.pending.resolve(review, opened=opened, closed=closed, before=before)
        if self.freeze_keep and (self.pending.proposal.keep != REFERENCE.keep
                                 or parent.active.keep != REFERENCE.keep):
            raise ValueError("Frozen retention changed")
        new = Series(freeze_keep=self.freeze_keep)
        object.__setattr__(new, "supervisor", parent)
        object.__setattr__(new, "training", self.training)
        return new
