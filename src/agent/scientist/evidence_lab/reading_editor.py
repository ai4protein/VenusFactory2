"""Offline, budgeted literature ranking. The selector sees ranks only."""
from dataclasses import dataclass
from random import Random
from typing import Iterable

N, K, D, MASS = 8, 2, 6, 120
# Sixty is divisible by every possible nonzero count in either decision set.
UNIT = 60
Vector = tuple[int, ...]


def _check(ok: bool) -> None:
    if not ok:
        raise ValueError("Invalid rank or feedback record")


@dataclass(frozen=True)
class Pool:
    """One column per ranking method. Seven is the best possible score."""
    ranks: tuple[Vector, ...]

    def __post_init__(self):
        _check(type(self.ranks) is tuple and len(self.ranks) == N)
        for row in self.ranks:
            _check(type(row) is tuple and len(row) == D and all(type(x) is int for x in row))
        _check(all(sorted(x) == list(range(N)) for x in zip(*self.ranks)))


@dataclass(frozen=True)
class Rule:
    weights: Vector

    def __post_init__(self):
        w = self.weights
        _check(type(w) is tuple and len(w) == D and all(type(x) is int and x >= 0 for x in w))
        _check(sum(w) == MASS)

    def choose(self, pool: Pool) -> tuple[int, ...]:
        _check(type(pool) is Pool)
        scores = [sum(x*w for x, w in zip(row, self.weights)) for row in pool.ranks]
        return tuple(sorted(range(N), key=lambda i: -scores[i])[:K])

    def commit(self, pool: Pool) -> "Decision":
        return Decision(self, pool, self.choose(pool))


@dataclass(frozen=True)
class Decision:
    """A checkable record of what the parent selected before the audit."""
    rule: Rule
    pool: Pool
    selected: tuple[int, ...]

    def __post_init__(self):
        _check(type(self.rule) is Rule and type(self.pool) is Pool)
        _check(type(self.selected) is tuple and all(type(i) is int for i in self.selected))
        _check(self.rule.choose(self.pool) == self.selected)

    def reveal(self, labels: Vector) -> "Review":
        return Review(self, labels)


@dataclass(frozen=True)
class Review:
    decision: Decision
    labels: Vector

    def __post_init__(self):
        _check(type(self.decision) is Decision)
        _check(type(self.labels) is tuple and len(self.labels) == N)
        _check(all(type(y) is int and y in (0, 1) for y in self.labels))

    def yield_count(self) -> int:
        return sum(self.labels[i] for i in self.decision.selected)

    def shuffle(self, rng: Random) -> "Review":
        """Reassign outcomes inside each decision set, preserving exact yield."""
        out = list(self.labels)
        for picked in (True, False):
            slots = [i for i in range(N) if (i in self.decision.selected) == picked]
            block = [out[i] for i in slots]
            rng.shuffle(block)
            for i, value in zip(slots, block):
                out[i] = value
        return self.decision.reveal(tuple(out))


@dataclass(frozen=True)
class Feedback:
    """Only aggregated numerical evidence is available to the editor."""
    total: int
    correctable: int
    missed: Vector
    admitted: Vector

    def __post_init__(self):
        _check(type(self.total) is int and type(self.correctable) is int)
        _check(0 <= self.correctable <= self.total and self.total > 0)
        for v in (self.missed, self.admitted):
            _check(type(v) is tuple and len(v) == D)
            _check(all(type(x) is int and abs(x) <= UNIT*(N-1)*self.correctable for x in v))

    def contrast(self) -> Vector:
        return tuple(m-a for m, a in zip(self.missed, self.admitted))


def _center(scores: Vector, slots: list[int], bad: list[int]) -> int:
    def mean(group):
        return (UNIT // len(group)) * sum(scores[i] for i in group)
    return mean(bad) - mean(slots)


def summarize(rule: Rule, history: Iterable[Review]) -> Feedback:
    """Center errors at the conditional mean under within-set reassignment.

    The two types of error can describe the same lost slot. A correctable
    pool contributes once, regardless of the number of possible swaps.
    """
    n = usable = 0
    missed, admitted = [0]*D, [0]*D
    for item in history:
        _check(type(item) is Review and item.decision.rule == rule)
        n += 1
        read = list(item.decision.selected)
        other = [i for i in range(N) if i not in read]
        failed = [i for i in read if not item.labels[i]]
        lost = [i for i in other if item.labels[i]]
        if failed and lost:
            usable += 1
            for j, column in enumerate(zip(*item.decision.pool.ranks)):
                missed[j] += _center(column, other, lost)
                admitted[j] += _center(column, read, failed)
    return Feedback(n, usable, tuple(missed), tuple(admitted))


def blend(parent: Rule, support: Vector, strength: int) -> Rule:
    """Allocate a declared fraction of mass by deterministic largest remainder."""
    _check(type(parent) is Rule and type(support) is tuple and len(support) == D)
    _check(all(type(x) is int for x in support))
    _check(type(strength) is int and 0 <= strength <= MASS)
    positive = [max(0, x) for x in support]
    amount = sum(positive)
    if not amount:
        return parent
    denom = MASS * amount
    shares = [divmod((MASS-strength)*amount*w + MASS*strength*p, denom)
              for w, p in zip(parent.weights, positive)]
    weights = [base for base, _ in shares]
    order = sorted(range(D), key=lambda j: -shares[j][1])
    for index in order[:MASS-sum(weights)]:
        weights[index] += 1
    return Rule(tuple(weights))


def correct(parent: Rule, feedback: Feedback) -> Rule:
    """A fixed, executable positive control for a future editor comparison."""
    _check(type(feedback) is Feedback)
    return blend(parent, feedback.contrast(), MASS//2)
