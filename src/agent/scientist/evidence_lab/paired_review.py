"""Offline review of revisions to two-stage bibliographic decision rules.

Each completed case supplies matched future differences (proposal minus
incumbent) even after a refusal. Replay all four combinations on the same
opportunities. Neither a changed gate nor its measured improvement is a
deployment instruction. Public data adapters can also use the pure adjudicator
with their own precommitted admission and retention votes.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from itertools import product

from .offline_replay import Rule, State


@dataclass(frozen=True, slots=True)
class Choice:
    """Positive entry installs for the trial. Positive keep retains for audit."""

    entry: bool
    keep: bool

    def __post_init__(self):
        if type(self.entry) is not bool or type(self.keep) is not bool:
            raise ValueError("Expected binary votes")


UNCHANGED, RETENTION, ADMISSION, BOTH = (Choice(*bits) for bits in product((False, True), repeat=2))
COMBINATIONS = (UNCHANGED, RETENTION, ADMISSION, BOTH)


def _check_key(key):
    if type(key) is not str or not 0 < len(key) <= 120 or not key.isascii() or not key.isprintable():
        raise ValueError("Invalid case key")


def _check_score(value):
    if (type(value) is not Fraction or abs(value) > 1
            or value.denominator.bit_length() > 32):
        raise ValueError("Expected an exact difference between two bounded utilities")


@dataclass(frozen=True, slots=True)
class Matched:
    """Two votes for identical evidence. Keep is always the forced-trial vote."""

    key: str
    current: Choice
    proposed: Choice
    trial: Fraction
    audit: Fraction

    def __post_init__(self):
        _check_key(self.key)
        if type(self.current) is not Choice or type(self.proposed) is not Choice:
            raise ValueError("Votes for both rules are required")
        _check_score(self.trial)
        _check_score(self.audit)

    def evaluate(self, change: Choice) -> tuple[Fraction, Fraction]:
        """Return the two-window mean and the forced audit alone, relative to refusal."""
        enter = self.proposed.entry if change.entry else self.current.entry
        keep = self.proposed.keep if change.keep else self.current.keep
        forced = self.audit if keep else Fraction()
        actual = (self.trial + forced) / 2 if enter else Fraction()
        return actual, forced


@dataclass(frozen=True, slots=True)
class Batch:
    """All cases in a batch mature at the same time, before a later decision."""

    closed: int
    cases: tuple[Matched, ...]

    def __post_init__(self):
        if type(self.closed) is not int or self.closed < 0:
            raise ValueError("Invalid release time")
        if (type(self.cases) is not tuple or not self.cases
                or any(type(x) is not Matched for x in self.cases)):
            raise ValueError("Expected a nonempty completed batch")


@dataclass(frozen=True, slots=True)
class Evidence:
    """Average of batch means. Each ordered batch receives the same weight."""

    change: Choice
    payoff: tuple[Fraction, ...]
    forced: tuple[Fraction, ...]

    def improves(self, other: Evidence, *, forced=False) -> bool:
        left = self.forced if forced else self.payoff
        right = other.forced if forced else other.payoff
        differences = [a - b for a, b in zip(left, right, strict=True)]
        # Tied batches abstain. Both net utility and the number of better
        # batches must favor the change. This is a decision heuristic.
        return (sum(differences) > 0 and
                sum(d > 0 for d in differences) > sum(d < 0 for d in differences))


@dataclass(frozen=True, slots=True)
class Review:
    selected: Choice
    alternatives: tuple[Evidence, ...]
    eligible: tuple[Choice, ...]
    n: int


def adjudicate(history: tuple[Batch, ...], *, before: int) -> Review:
    """Reject unripe or repeated cases. Tied improvements prefer fewer edits.

    Require the full path to improve. Replacing retention must also improve
    the common forced comparison. A joint replacement must beat either
    single replacement, so a beneficial edit cannot carry a harmful one.
    """
    if type(before) is not int or before < 0 or type(history) is not tuple:
        raise ValueError("Invalid review clock or history")
    seen = set()
    last = -1
    for block in history:
        if type(block) is not Batch or not last < block.closed < before:
            raise ValueError("History must be ordered, completed and strictly prior")
        last = block.closed
        for case in block.cases:
            if case.key in seen:
                raise ValueError("Repeated case in the review history")
            seen.add(case.key)

    def score(mask):
        payoff, forced = [], []
        for block in history:
            actual, common = zip(*(case.evaluate(mask) for case in block.cases))
            payoff.append(sum(actual) / len(actual))
            forced.append(sum(common) / len(common))
        return Evidence(mask, tuple(payoff), tuple(forced))

    return _select_evidence(tuple(map(score, COMBINATIONS)), len(seen))


def _select_evidence(scores: tuple[Evidence, ...], observations: int) -> Review:
    """Apply the same policy to matched votes and separately replayed hybrids."""
    if tuple(s.change for s in scores) != COMBINATIONS:
        raise ValueError("Incomplete or misordered comparator set")
    incumbent, retain, admit, joint = scores
    ok = [incumbent]
    if admit.improves(incumbent):
        ok.append(admit)
    safe = retain.improves(incumbent, forced=True)
    if safe and retain.improves(incumbent):
        ok.append(retain)
    if safe and all(joint.improves(x) for x in (incumbent, retain, admit)):
        ok.append(joint)
    # Stable order prefers admission over retention for an exact same-size tie.
    chosen = max(ok, key=lambda x: sum(x.payoff))
    return Review(chosen.change, scores, tuple(x.change for x in ok), observations)


@dataclass(frozen=True, slots=True)
class Observation:
    """A completed independent offer in the native offline replay language."""

    key: str
    signals: tuple[Fraction, Fraction]
    trial: Fraction
    audit: Fraction

    def __post_init__(self):
        _check_key(self.key)
        if type(self.signals) is not tuple or len(self.signals) != 2:
            raise ValueError("Expected paired prefix signals")
        for value in (*self.signals, self.trial, self.audit):
            _check_score(value)


def _vote(rule: Rule, item: Observation) -> Choice:
    # Independent offers reset the within-offer state. There is no feedback
    # between unrelated papers. No audit field enters either decision.
    entry = State(rule).begin((item.signals,))
    trial = entry.trial((item.trial,))
    return Choice(entry.admit[0], trial.forced[0])


def matched_batch(current: Rule, proposed: Rule, cases: tuple[Observation, ...], *, closed: int) -> Batch:
    if type(current) is not Rule or type(proposed) is not Rule:
        raise ValueError("Two offline rules are required")
    if type(cases) is not tuple or any(type(v) is not Observation for v in cases):
        raise ValueError("Invalid observation batch")
    return Batch(closed, tuple(Matched(v.key, _vote(current, v), _vote(proposed, v),
                                      v.trial, v.audit) for v in cases))


def combine(current: Rule, proposed: Rule, selection: Choice) -> Rule:
    if type(current) is not Rule or type(proposed) is not Rule or type(selection) is not Choice:
        raise ValueError("Expected two rules and a selection")
    prior, new = current.to_data(), proposed.to_data()
    return Rule({"entry": (new if selection.entry else prior)["entry"],
                 "keep": (new if selection.keep else prior)["keep"]})


@dataclass(frozen=True, slots=True)
class Revision:
    """One offline decision on a proposed change, with a separate reversal check."""

    before: int
    submitted_at: int | None
    opened: int | None
    decision: str
    submitted: Rule | None
    challenger: Review | None
    reversal: Review | None
    active: Rule


@dataclass(frozen=True, slots=True, init=False)
class Supervisor:
    """An immutable record for a single offline review series.

    Each call consumes one new, fully observed batch. First check the previous
    version against the installed version using only evidence collected since
    installation. If a reversal wins, record but do not apply a concurrent
    submission. Its parent has changed. A caller must submit it explicitly
    again for evaluation against the new parent. Otherwise
    evaluate the submission on all completed batches. Never rewrite history.
    """

    active: Rule
    prior: Rule | None = None
    installed: int = 0
    development: frozenset[str] = frozenset()
    batches: tuple[tuple[int, tuple[Observation, ...]], ...] = ()
    trace: tuple[Revision, ...] = ()

    def __init__(self, active: Rule):
        if type(active) is not Rule:
            raise ValueError("Invalid review program")
        object.__setattr__(self, "active", active)
        object.__setattr__(self, "prior", None)
        object.__setattr__(self, "installed", 0)
        object.__setattr__(self, "development", frozenset())
        object.__setattr__(self, "batches", ())
        object.__setattr__(self, "trace", ())

    def nominate(self, proposal: Rule, *, submitted: int, training: frozenset[str]) -> Pending:
        """Bind a submission to this parent before a separate evaluation batch."""
        return Pending(self, proposal, submitted, training)

    def advance(self, proposal: Rule | None, observations: tuple[Observation, ...], *,
                closed: int, before: int) -> Supervisor:
        """The current proposal is screened in sample, never counted as a test."""
        return self._update(proposal, observations, closed, before, 0, None, None, self.development)

    def _update(self, proposal, observations, closed, before, start, submitted_at, opened, development):
        if proposal is not None and type(proposal) is not Rule:
            raise ValueError("Expected an offline proposal or a missing delivery")
        batches = self.batches + ((closed, observations),)
        if (type(closed) is not int or type(before) is not int or not 0 <= closed < before
                or (self.trace and closed < self.trace[-1].before)):
            raise ValueError("The new batch must follow the last decision and mature before this one")
        if len(batches) > 64:
            raise ValueError("Series limit exceeded")
        seen = set()
        for _, items in batches:
            if type(items) is not tuple or any(type(x) is not Observation for x in items):
                raise ValueError("Invalid observations")
            for item in items:
                if item.key in seen:
                    raise ValueError("Repeated case")
                seen.add(item.key)
        if any(item.key in development for item in observations):
            raise ValueError("Reused development case in this lineage")
        if len(seen) > 8192:
            raise ValueError("Too many opportunities")

        def compare(rule, start):
            blocks = tuple(matched_batch(self.active, rule, items, closed=end)
                           for end, items in batches[start:])
            return adjudicate(blocks, before=before)

        reversal = candidate = None
        active, prior, installed = self.active, self.prior, self.installed
        if prior is not None:
            reversal = compare(prior, installed)
            if reversal.selected != UNCHANGED:
                active = combine(active, prior, reversal.selected)
                # Do not oscillate back to the revoked components automatically.
                prior = None if active == prior else prior
                installed = len(batches)
        if active != self.active:
            decision = "revert"
        else:
            # Validate the release even when the author failed to deliver.
            review = compare(proposal if proposal is not None else active, start)
            if proposal is None:
                decision = "missing"
            else:
                candidate = review
                active = combine(active, proposal, review.selected)
                if active == self.active:
                    decision = "reject"
                else:
                    decision = "revise"
                    prior, installed = self.active, len(batches)
        event = Revision(before, submitted_at, opened, decision, proposal, candidate, reversal, active)
        result = Supervisor(active)
        object.__setattr__(result, "prior", prior)
        object.__setattr__(result, "installed", installed)
        object.__setattr__(result, "development", development)
        object.__setattr__(result, "batches", batches)
        object.__setattr__(result, "trace", self.trace + (event,))
        return result


@dataclass(frozen=True, slots=True)
class Pending:
    """A prospective review under caller-provided case identities and times.

    Neither a wall clock nor source provenance is inferred here. Data custody
    must guarantee the declared chronology. A returned branch has no effect on
    another branch or the service.
    """

    parent: Supervisor
    proposal: Rule
    submitted: int
    training: frozenset[str]

    def __post_init__(self):
        if type(self.parent) is not Supervisor or type(self.proposal) is not Rule:
            raise ValueError("A nomination must bind one parent and one rule")
        if (type(self.submitted) is not int or self.submitted < 0
                or (self.parent.trace and self.submitted < self.parent.trace[-1].before)):
            raise ValueError("The parent must exist at nomination")
        if type(self.training) is not frozenset or len(self.training) > 8192:
            raise ValueError("Expected a frozen set of development keys")
        # Keep already declared exclusions even after a rejection or reversion.
        combined = self.training | self.parent.development
        if len(combined) > 8192:
            raise ValueError("Too many distinct development keys")
        object.__setattr__(self, "training", combined)
        for key in self.training:
            _check_key(key)

    def resolve(self, observations: tuple[Observation, ...], *, opened: int,
                closed: int, before: int) -> Supervisor:
        if (type(opened) is not int or type(closed) is not int
                or not self.submitted < opened <= closed):
            raise ValueError("Validation must open after submission")
        if (type(observations) is not tuple
                or any(type(x) is not Observation or x.key in self.training for x in observations)):
            raise ValueError("Expected new opportunities outside development")
        return self.parent._update(self.proposal, observations, closed, before,
                                   len(self.parent.batches), self.submitted, opened, self.training)
