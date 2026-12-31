"""Offline, numerical comparisons of reviewers on identical past menus.

A decision about a ranking closes before the associated delayed observation
becomes available. The next reviewer can be chosen using these completed
comparisons. This module has no endpoint, storage or deployment access.
"""
from __future__ import annotations

from dataclasses import dataclass

from . import audit_policy as p

UNIT = p.UNIT
OPTIONS = (0, 1, 2)
HITS = 2
Vector = tuple[int, int | None, int | None]


def _need(ok: bool) -> None:
    if not ok:
        raise ValueError("invalid reviewer comparison")


def _triple(x: Vector, high: int) -> None:
    _need(type(x) is tuple and len(x) == 3 and x[0] is not None)
    _need(all(v is None or (type(v) is int and 0 <= v <= high) for v in x))


def _same(left: Vector, right: Vector) -> None:
    _need(all((a is None) == (b is None) for a, b in zip(left, right, strict=True)))


@dataclass(frozen=True, slots=True)
class Offer:
    """Paired hits in the immediate check and earlier, already revealed checks.

    Positions 0, 1 and 2 refer to keep, adopt and return. The prior is in
    thousandths. Overlap counts the common members of the two shortlists.
    """

    turn: int
    now: Vector
    prior: Vector
    overlap: Vector
    history: tuple[Vector, ...]

    def __post_init__(self):
        _need(type(self.turn) is int and 1 <= self.turn <= 5)
        _need(type(self.history) is tuple and len(self.history) in (0, self.turn - 1))
        _triple(self.now, HITS)
        _triple(self.prior, UNIT)
        _triple(self.overlap, HITS)
        _need(self.overlap[0] == HITS)
        _same(self.now, self.prior)
        _same(self.now, self.overlap)
        for row in self.history:
            _triple(row, HITS)
            _same(self.now, row)
        for k in (1, 2):
            if self.now[k] is not None:
                _need(abs(self.now[k] - self.now[0]) <= HITS - self.overlap[k])

    def features(self) -> dict[int, dict[str, int]]:
        rows = {}
        for k in (1, 2):
            if self.now[k] is None:
                continue
            r = 3 - k
            other = self.now[r] is not None
            a = self.now[k] - self.now[0]
            f = self.prior[k] - self.prior[0]
            history = [v[k] - v[0] for v in self.history]
            n = max(1, len(history))
            rows[k] = dict(
                g=p.scaled(a, HITS), s=p.sign(a), b=p.scaled(self.now[0], HITS),
                f=p.scaled(5 * f, UNIT), p=p.sign(f),
                t=p.scaled(HITS - self.overlap[k], HITS),
                x=p.scaled(sum(history), HITS * n), h=p.scaled(sum(v > 0 for v in history), n),
                d=p.scaled(sum(v < 0 for v in history), n),
                q=p.scaled(len(history), 4), r=UNIT * int(k == 2), c=UNIT * int(other),
                o=p.scaled(self.now[r] - self.now[0], HITS) if other else 0,
                k=p.scaled(5 * (self.prior[r] - self.prior[0]), UNIT) if other else 0,
                a=200 * self.turn,
            )
        return rows


@dataclass(frozen=True, slots=True)
class Closed:
    """A past verdict and the subsequent observations of all legal options."""

    panel: int
    choice: int
    hits: Vector

    def __post_init__(self):
        _need(type(self.panel) is int and self.panel >= 0)
        _triple(self.hits, HITS)
        _need(type(self.choice) is int and self.choice in OPTIONS and self.hits[self.choice] is not None)

    @property
    def chosen(self) -> int:
        return self.hits[self.choice]

    @property
    def harmful(self) -> bool:
        return self.chosen < self.hits[0]

    @property
    def missed(self) -> bool:
        return self.choice == 0 and any(v is not None and v > self.chosen for v in self.hits[1:])

    @property
    def wrong_return(self) -> bool:
        return self.choice == 2 and self.harmful


def learner_step(rule: p.Rule, visible: dict, memory: tuple[int, int], closed: Closed):
    """Assign credit for misses or harmful choices after, never before, a verdict."""
    _need(type(rule) is p.Rule and type(closed) is Closed)
    _need(type(memory) is tuple and len(memory) == 2)
    _need(all(type(v) is int and abs(v) <= UNIT for v in memory))
    _need(type(visible) is dict and all(type(k) is int and k in (1, 2) for k in visible))
    for view in visible.values():
        _need(type(view) is dict and set(view) == set(p.VIEW) - {"m", "n"})
        _need(all(type(v) is int and abs(v) <= UNIT for v in view.values()))
    evidence = p.after(visible, memory, closed.hits, closed.choice, HITS)
    return tuple(rule.credit(evidence[i]) if i in evidence else memory[i - 1] for i in (1, 2))


def comparison(active: tuple[Closed, ...], trial: tuple[Closed, ...], *, return_to: bool, rival: bool):
    """Compare two shadow reviews of the very same, already closed deliberations."""
    _need(type(return_to) is bool and type(rival) is bool)
    _need(type(active) is tuple and type(trial) is tuple and 1 <= len(active) == len(trial) <= 5)
    pairs = list(zip(active, trial, strict=True))
    _need(all(type(x) is Closed and type(y) is Closed and x.panel == y.panel and x.hits == y.hits for x, y in pairs))
    _need(all(x.panel < y.panel for x, y in zip(active, active[1:])))
    delta = [y.chosen - x.chosen for x, y in pairs]
    n = len(pairs)
    return dict(
        t=p.scaled(delta[-1], HITS), x=p.scaled(sum(delta), HITS * n),
        h=p.scaled(sum(v > 0 for v in delta), n), d=p.scaled(sum(v < 0 for v in delta), n),
        u=p.scaled(sum(x.harmful - y.harmful for x, y in pairs), n),
        v=p.scaled(sum(x.missed - y.missed for x, y in pairs), n),
        w=p.scaled(sum(x.wrong_return - y.wrong_return for x, y in pairs), n),
        z=p.scaled(sum(x.choice != y.choice for x, y in pairs), n),
        i=200 * n, r=UNIT * int(return_to), c=UNIT * int(rival),
    )


def succession(rule: p.Rule, active: tuple[Closed, ...], new: tuple[Closed, ...] | None,
               previous: tuple[Closed, ...] | None) -> int:
    """The current reviewer decides who judges the next ranking proposal.

    Retention has value zero. Exact ties prefer retention, adoption, return.
    """
    _need(type(rule) is p.Rule and type(active) is tuple and 1 <= len(active) <= 5)
    _need(all(type(v) is Closed for v in active))
    _need(all(x.panel < y.panel for x, y in zip(active, active[1:])))
    scores = {0: 0}
    candidates = (active, new, previous)
    for k in (1, 2):
        if candidates[k] is not None:
            view = comparison(active, candidates[k], return_to=k == 2, rival=candidates[3 - k] is not None)
            scores[k] = rule.probe.score(view)
    return max(scores, key=lambda k: (scores[k], -k))
