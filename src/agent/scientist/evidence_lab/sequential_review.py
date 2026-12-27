"""Learn three sequential decisions from delayed, matched offline evaluations.

Each case compares a proposed method to its parent. Evidence arrives in four
parts, all in the same integer unit. Observe the counterfactual pair even
after refusal. Only a completed case is eligible for calibration. No method
is run, installed or restored by this module.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, replace
import re


_LIMIT = 10**9
_MAX_HISTORY = 512
_ACTIONS = ("refuse", "withdraw", "restore", "retain")


def _integer(n, bound=_LIMIT):
    if type(n) is not int or abs(n) > bound:
        raise ValueError("Expected a bounded integer")


def _vector(t, size, limit):
    if type(t) is not tuple or len(t) != size:
        raise ValueError("Wrong score dimension")
    for n in t:
        _integer(n, limit)


@dataclass(frozen=True, slots=True)
class Comparison:
    """Key the same paired test at every stage, even across a change of rule."""

    case: str
    parent: str
    proposal: str

    def __post_init__(self):
        for x in (self.case, self.parent, self.proposal):
            if type(x) is not str or not re.fullmatch("[0-9a-f]{64}", x):
                raise ValueError("Expected a version or case digest")
        if self.parent == self.proposal:
            raise ValueError("Record duplicate deliveries separately")


@dataclass(frozen=True, slots=True)
class Policy:
    """Integer scores from successive prefixes. Advance only above a cutoff.

    Each row uses all measurements available to that vote. The optional
    movement penalty is expressed in units of payoff per unit of evidence,
    rescaling for the sum of absolute coefficients. A zero penalty permits
    unregularized calibration. Frozen use skips learning entirely.
    """

    weights: tuple = ((1,), (1, 1), (1, 1, 1))
    cuts: tuple = (0, 0, 0)
    penalty: tuple = (1, 1, 1)

    def __post_init__(self):
        if type(self.weights) is not tuple or len(self.weights) != 3:
            raise ValueError("Three prefix rules required")
        for i, row in enumerate(self.weights, 1):
            _vector(row, i, 100)
            if not any(row):
                raise ValueError("Score must have a nonzero coefficient")
        _vector(self.cuts, 3, 300 * _LIMIT + 1)
        _vector(self.penalty, 3, 10_000)
        if min(self.penalty) < 0:
            raise ValueError("Negative penalty")

    def _score(self, evidence):
        weights = self.weights[len(evidence) - 1]
        return sum(x * w for x, w in zip(evidence, weights, strict=True))

    def _advance(self, prefix):
        return self._score(prefix) > self.cuts[len(prefix) - 1]

    def calibrate(self, history):
        """Keep the prior unless full-path payoff improves on the replay.

        This is an in-sample check against the declared prior. New tasks
        still have to test transfer and any change from the last snapshot.
        """
        candidate = self.propose(history)
        if candidate == self:
            return self

        def payoff(rule):
            return sum(Result(Review(r.key, rule, r.prefix), r.follow_up).realized
                       for r in history)

        return candidate if payoff(candidate) > payoff(self) else self

    def propose(self, history):
        """Refit from the declared prior, using matched shadow observations.

        Start at the final review. For earlier decisions, price the later
        periods using the *refitted* downstream votes. All offers are
        rejudged, regardless of which actions were originally reached.
        """
        if (type(history) is not tuple or len(history) > _MAX_HISTORY or
                any(type(r) is not Result for r in history) or
                len({r.key.case for r in history}) != len(history)):
            raise ValueError("Expected distinct, completed comparisons")
        future = [0] * len(history)
        cuts = list(self.cuts)
        for j in (2, 1, 0):
            scores = [self._score(r.prefix[:j + 1]) for r in history]
            values = [r.gains[j] + v for r, v in zip(history, future, strict=True)]
            scale = sum(map(abs, self.weights[j]))
            cuts[j] = _fit(scores, values, cuts[j], scale, self.penalty[j])
            future = [v if score > cuts[j] else 0 for score, v in zip(scores, values, strict=True)]
        return replace(self, cuts=tuple(cuts))


def _fit(scores, values, initial, scale, penalty):
    """Exact maximization on integer breakpoints with the prior as tie break."""
    by_score = defaultdict(int)
    for s, v in zip(scores, values, strict=True):
        by_score[s] += v
    candidates = {initial}
    for s in by_score:
        candidates.update((s - 1, s))
    remaining = sum(values)
    best = None
    for threshold in sorted(candidates):
        remaining -= by_score.get(threshold, 0)
        distance = abs(threshold - initial)
        key = scale * remaining - penalty * distance, -distance, -threshold
        if best is None or key > best:
            best = key
    return -best[2]


@dataclass(frozen=True, slots=True)
class Review:
    """The rule is fixed at entry. Later scores cannot change earlier votes."""

    key: Comparison
    policy: Policy
    prefix: tuple

    def __post_init__(self):
        if type(self.key) is not Comparison or type(self.policy) is not Policy:
            raise ValueError("Invalid comparison")
        if type(self.prefix) is not tuple or not 1 <= len(self.prefix) <= 3:
            raise ValueError("Only initial, trial and monitoring evidence may enter a vote")
        _vector(self.prefix, len(self.prefix), _LIMIT)

    @property
    def votes(self):
        """Include hypothetical downstream votes, even for a declined offer."""
        return tuple(self.policy._advance(self.prefix[:i]) for i in range(1, len(self.prefix) + 1))

    @property
    def action(self):
        bits = self.votes
        if False in bits:
            return _ACTIONS[bits.index(False)]
        return ("try", "install", "retain")[len(bits) - 1]

    @property
    def active(self):
        """Installed method. A trial earns its own payoff before installation."""
        return self.key.proposal if self.action in ("install", "retain") else self.key.parent


@dataclass(frozen=True, slots=True)
class Result:
    review: Review
    follow_up: int

    def __post_init__(self):
        if type(self.review) is not Review or len(self.review.prefix) != 3:
            raise ValueError("Awaiting a final vote")
        _integer(self.follow_up)

    @property
    def key(self):
        return self.review.key

    @property
    def prefix(self):
        return self.review.prefix

    @property
    def gains(self):
        return (*self.prefix[1:], self.follow_up)

    @property
    def realized(self):
        periods = _ACTIONS.index(self.review.action)
        return sum(self.gains[:periods])

    @property
    def advantages(self):
        """Hindsight value of advancing with optimal later decisions."""
        b, c, d = self.gains
        install = c + max(0, d)
        return b + max(0, install), install, d

    @property
    def losses(self):
        """Disjoint costs in order of reached decisions, never shadow votes."""
        costs = []
        reached = True
        for value, advance in zip(self.advantages, self.review.votes, strict=True):
            costs.extend((max(0, value) if reached and not advance else 0,
                          max(0, -value) if reached and advance else 0))
            reached = reached and advance
        return dict(zip(("missed_trial", "harmful_trial", "missed_installation",
                         "harmful_installation", "wrong_restore", "missed_restore"),
                        costs, strict=True))


@dataclass(frozen=True, slots=True)
class Ledger:
    """A replay branch. Only the current branch consumes a delayed observation."""

    prior: Policy = Policy()
    learn: bool = True
    pending: tuple = ()
    completed: tuple = ()
    frozen: Policy | None = None

    def __post_init__(self):
        if self.frozen is not None and type(self.frozen) is not Policy:
            raise ValueError("Invalid policy snapshot")
        if type(self.prior) is not Policy or type(self.learn) is not bool:
            raise ValueError("Expected a policy and explicit learning switch")
        if (type(self.pending) is not tuple or type(self.completed) is not tuple or
                any(type(x) is not Review for x in self.pending) or
                any(type(x) is not Result for x in self.completed)):
            raise ValueError("Invalid ledger")
        keys = [x.key.case for x in self.pending + self.completed]
        if len(keys) != len(set(keys)) or len(keys) > _MAX_HISTORY:
            raise ValueError("Repeated case or full branch")

    @property
    def policy(self):
        if self.frozen is not None:
            return self.frozen
        return self.prior.calibrate(self.completed) if self.learn else self.prior

    def freeze(self) -> Ledger:
        """Capture the fitted policy. New observations remain in the ledger."""
        return replace(self, frozen=self.policy)

    def resume(self) -> Ledger:
        """Return to the underlying mode, including observations during the pause."""
        return replace(self, frozen=None)

    def revise(self, prior: Policy, *, learn: bool) -> Ledger:
        """Replace the program for new cases only. Always keep previous records.

        With learn=True refit the replacement on all completed cases.
        With learn=False use the supplied rule as is, without calibration.
        """
        return replace(self, prior=prior, learn=learn, frozen=None)

    def start(self, key: Comparison, initial: int) -> Ledger:
        new = Review(key, self.policy, (initial,))
        return replace(self, pending=self.pending + (new,))

    def current(self, key: Comparison) -> Review:
        if type(key) is Comparison:
            for vote in self.pending:
                if vote.key == key:
                    return vote
        raise ValueError("Unknown or already completed comparison")

    def observe(self, key: Comparison, stage: str, gain: int) -> Ledger:
        """Supply trial, monitor and follow-up in order within this case."""
        vote = self.current(key)
        expected = ("trial", "monitor", "follow_up")[len(vote.prefix) - 1]
        if type(stage) is not str or stage != expected:
            raise ValueError("Out-of-order evidence")
        others = tuple(v for v in self.pending if v.key != key)
        if stage == "follow_up":
            result = Result(vote, gain)
            return replace(self, pending=others, completed=self.completed + (result,))
        advanced = replace(vote, prefix=vote.prefix + (gain,))
        return replace(self, pending=others + (advanced,))
