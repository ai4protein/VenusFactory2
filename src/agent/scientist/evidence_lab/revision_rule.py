"""Offline feedback-dependent decision procedures for matched literature offers.

A procedure is bounded arithmetic, never executable source. History can carry
delayed outcomes from an earlier judge. No production policy is installed.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
from typing import Mapping

import numpy as np

from . import matched_votes as m
from . import salience as s
from .screening import unique

A = frozenset(("a", "s"))
B = A | {"b", "t"}
PAST = frozenset(("a0", "s0", "same_a"))
EVIDENCE = frozenset(("observed", "n", "ess", "b_sum", "c_sum", "trial_sum",
                      "miss_reject", "miss_withdraw", "bad_accept"))
FIELDS = {
    "trial_weight": A | PAST,
    "keep_weight": B | PAST | {"b0", "t0", "same_b"},
    "trial": A | EVIDENCE,
    "keep": B | EVIDENCE,
}
MAX_HISTORY = 512
BATCH = 128


def _program(raw):
    if type(raw) is not str or not 0 < len(raw) <= 8000:
        raise ValueError("Expected a short JSON procedure")
    try:
        tree = json.loads(raw, object_pairs_hook=unique)
    except RecursionError as error:
        raise ValueError("Excessive JSON nesting") from error
    if type(tree) is not dict or set(tree) != set(FIELDS):
        raise ValueError("Expected both weights and both scores")
    for key, variables in FIELDS.items():
        if s._size(tree[key], variables, 1) > s.MAX_NODES:
            raise ValueError("Expression too large")
    return tree


def _preset(trial_weight, keep_weight, evidence):
    value = dict(trial_weight=trial_weight, keep_weight=keep_weight,
                 trial=["add", ["mul", 16, "a"], evidence],
                 keep=["add", ["mul", 4, ["add", "a", "b"]], "c_sum"])
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


POOLED = _preset(1, 1, ["add", "b_sum", "c_sum"])
CONDITIONAL = _preset("same_a", ["mul", "same_a", "same_b"], "trial_sum")


def _gain(pair):
    if type(pair) is not tuple:
        raise ValueError("Expected an immutable observation pair")
    m._pair(pair)


@dataclass(frozen=True)
class Offer:
    key: str
    source: str
    proposal: str
    journals: tuple[str, ...]
    a: tuple[int, int]
    b: tuple[int, int]

    def __post_init__(self):
        for value in (self.key, self.source, self.proposal):
            m._name(value)
        if (type(self.journals) is not tuple or len(self.journals) != 6
                or len({m._name(j) for j in self.journals}) != 6):
            raise ValueError("Need six distinct journal groups")
        _gain(self.a)
        _gain(self.b)


@dataclass(frozen=True)
class Decision(m.Ballot):
    """Bind the source, proposal and journals before any outcomes are joined."""
    offer: Offer

    def __post_init__(self):
        super().__post_init__()
        if type(self.offer) is not Offer or (self.key, self.a, self.b) != (
            self.offer.key, self.offer.a, self.offer.b
        ):
            raise ValueError("Offer and ballot differ")


@dataclass(frozen=True)
class Feedback:
    offer: Offer
    action: str
    c: tuple[int, int]

    def __post_init__(self):
        if type(self.offer) is not Offer or type(self.action) is not str or self.action not in ("R", "W", "A"):
            raise ValueError("Unrecognized historical decision")
        _gain(self.c)


def feedback(offers, votes, outcomes, judge, *, expected):
    """Materialize a named judge's actual decisions only after a complete release."""
    offers, votes = tuple(offers), tuple(votes)
    index = {row.key: row for row in offers}
    outcomes = {key: tuple(outcome) for key, outcome in outcomes.items()}
    report = m.release(votes, outcomes)
    if len(index) != len(offers) or set(index) != set(report):
        raise ValueError("Offer binding")
    replay = {row.key: dict(row.votes)[judge] for row in ballots(offers, {judge: expected})}
    result = []
    for vote in votes:
        offer = index[vote.key]
        if type(vote) is not Decision or offer != vote.offer or judge not in report[vote.key]:
            raise ValueError("Changed observations or missing judge")
        if replay[vote.key] != report[vote.key][judge]["action"]:
            raise ValueError("Ballot does not match the expected rule")
        result.append(Feedback(offer, replay[vote.key], outcomes[vote.key]))
    return tuple(result)


def _identities(offers):
    seen = set()
    sources, proposals, journals = set(), set(), set()
    cases = set()
    groups, origins = {}, {}
    for offer in offers:
        if type(offer) is not Offer:
            raise ValueError("Invalid offer")
        case = (offer.proposal, frozenset(offer.journals))
        if offer.key in seen or case in cases:
            raise ValueError("Duplicate evidence")
        if origins.setdefault(offer.proposal, offer.source) != offer.source:
            raise ValueError("Proposal assigned to multiple sources")
        if any(groups.setdefault(j, offer.journals) != offer.journals for j in offer.journals):
            raise ValueError("Journal reassigned to another group or period")
        seen.add(offer.key)
        cases.add(case)
        sources.add(offer.source)
        proposals.add(offer.proposal)
        journals.update(offer.journals)
    return seen, sources, proposals, journals


@dataclass(frozen=True)
class Rule:
    program: str
    history: tuple[Feedback, ...] | None

    def __post_init__(self):
        _program(self.program)
        if self.history is not None:
            if (type(self.history) is not tuple or not 0 < len(self.history) <= MAX_HISTORY
                    or any(type(item) is not Feedback for item in self.history)):
                raise ValueError("Use None for missing feedback or a bounded, nonempty history")
            _identities(item.offer for item in self.history)


def fit(program, history):
    """Lazy fit. Only observations from this reset can contribute to the new rule."""
    return Rule(program, history)


def _pair_data(rows):
    data = np.asarray(rows, dtype=np.int64).reshape(-1, 2)
    x, y = data.T
    return (x+y)/200_000., np.abs(x-y)/200_000.


def _history(rows):
    a, s0 = _pair_data([item.offer.a for item in rows])
    b, t0 = _pair_data([item.offer.b for item in rows])
    c, _ = _pair_data([item.c for item in rows])
    action = np.asarray([item.action for item in rows], dtype="U1")
    # This counterfactual continuation uses the common reference on completed
    # cases, including refusals. Mistake losses use the observed action.
    sums = dict(b_sum=b, c_sum=c, trial_sum=b+c*(a+b > 0),
                miss_reject=(action == "R")*np.maximum(c, 0.),
                miss_withdraw=(action == "W")*np.maximum(c, 0.),
                bad_accept=(action == "A")*np.maximum(-c, 0.))
    return dict(a0=a, s0=s0, b0=b, t0=t0), sums


def _same(x, y, past_x, past_y):
    return (((x > 0) == (past_x > 0)) & ((np.abs(x) > y) == (np.abs(past_x) > past_y))).astype(float)


def _decision(stage, program, current, previous, summaries):
    size = len(current["a"])
    count = len(previous["a0"])
    env = {key: x[:, None] for key, x in current.items()}
    env.update(a0=previous["a0"], s0=previous["s0"])
    env["same_a"] = _same(env["a"], env["s"], env["a0"], env["s0"])
    if stage == "keep":
        env.update(b0=previous["b0"], t0=previous["t0"])
        env["same_b"] = _same(env["b"], env["t"], env["b0"], env["t0"])
    if count:
        weights = np.clip(s._eval(program[stage+"_weight"], env), 0., 1.)
        weights = np.broadcast_to(weights, (size, count))
        n = weights.sum(axis=1)
        # The effective size is scale invariant. Squaring the unscaled weights
        # can underflow, even for a one-case history with positive weight.
        peak = weights.max(axis=1, keepdims=True)
        relative = np.divide(weights, peak, where=peak>0, out=np.zeros_like(weights))
        norm = (relative*relative).sum(axis=1)
        ess = np.divide(relative.sum(axis=1)**2, norm, where=norm>0, out=np.zeros_like(n))
        stats = {key: (weights*value).sum(axis=1) for key, value in summaries.items()}
    else:
        n = ess = np.zeros(size)
        stats = {key: n for key in summaries}
    stats.update(current, observed=float(count>0), n=n, ess=ess)
    score = s._eval(program[stage], stats)
    return np.broadcast_to(np.rint(score*1e9) > 0, (size,))


def _actions(rule, offers):
    program = _program(rule.program)
    past, sums = _history(rule.history or ())
    first, spread = _pair_data([row.a for row in offers])
    enter = _decision("trial", program, dict(a=first, s=spread), past, sums)
    action = np.full(len(offers), "R", dtype="U1")
    if enter.any():
        b, t = _pair_data([offers[i].b for i in np.flatnonzero(enter)])
        current = dict(a=first[enter], s=spread[enter], b=b, t=t)
        action[enter] = np.where(_decision("keep", program, current, past, sums), "A", "W")
    return action.tolist()


def ballots(offers, judges: Mapping[str, Rule]):
    """Match fixed or revised judges on the same early observations, before C."""
    offers = tuple(offers)
    if not offers or not judges:
        raise ValueError("Need offers and judges")
    cases = _identities(offers)
    choices = {}
    for name, rule in judges.items():
        m._name(name)
        if type(rule) is not Rule:
            raise ValueError("Invalid rule")
        used = _identities(x.offer for x in (rule.history or ()))
        if any(left & right for left, right in zip(cases, used)):
            raise ValueError("Feedback overlaps a scoring key, source, proposal or journal")
        choices[name] = []
        for start in range(0, len(offers), BATCH):
            choices[name].extend(_actions(rule, offers[start:start+BATCH]))
    return tuple(Decision(row.key, row.a, row.b, tuple((k, v[i]) for k, v in choices.items()), row)
                 for i, row in enumerate(offers))
