"""Explicit offline protocol for learning from only two readings per pool.

Pass rank-only Pool objects to Session.request, open exactly the two returned
positions in the calling application, then pass two bits to Session.observe.
The session never receives a full set of labels. No I/O or default activation.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction as Q
from itertools import combinations
import json
from random import Random

from .offline_replay import _data, _evaluate, _literal, _unique
from .reading_editor import Pool, Rule, blend
from .return_policy import _expression


PAIRS = tuple(combinations(range(8), 2))
COLUMNS = tuple(Rule(tuple(120 * int(i == j) for i in range(6))) for j in range(6))
NAMES = dict(sample="h a r b d u v", edit="j q p x l n e f w", gate="g z m n t c v e f w")
BASE = dict(sample=["add", 1, ["mul", 8, "d"]], edit="x", gate="g")


def _check(condition):
    if not condition:
        raise ValueError("Invalid selective reading request or state")


@dataclass(frozen=True, init=False)
class Program:
    """Three bounded expression trees. No Python code or access to an environment."""
    trees: tuple

    def __init__(self, value):
        _check(type(value) is dict and value.keys() == NAMES.keys())
        expr = tuple(_expression(value[k], set(fields.split()))[0] for k, fields in NAMES.items())
        object.__setattr__(self, "trees", expr)

    @classmethod
    def parse(cls, compact):
        _check(type(compact) is str and 0 < len(compact) <= 8000)
        try:
            value = json.loads(compact, object_pairs_hook=_unique, parse_int=_literal,
                               parse_float=_literal, parse_constant=_literal)
        except RecursionError as error:
            raise ValueError("Excessive depth") from error
        return cls(value)

    def export(self):
        return {k: _data(t) for k, t in zip(NAMES, self.trees)}

    def value(self, name, **fields):
        _check(name in NAMES and fields.keys() == set(NAMES[name].split()))
        return _evaluate(self.trees[list(NAMES).index(name)], {k: Q(v) for k, v in fields.items()})


@dataclass(frozen=True)
class Versions:
    """A rollback restores the last displaced parent, popping one stack entry."""
    active: Rule = COLUMNS[5]
    earlier: tuple[Rule, ...] = ()
    last: tuple[str, Rule, Rule] | None = None

    def __post_init__(self):
        _check(type(self.active) is Rule and type(self.earlier) is tuple)
        _check(all(type(x) is Rule for x in self.earlier))
        if self.last is not None:
            _check(type(self.last) is tuple and len(self.last) == 3)
            _check(self.last[0] in ("hold", "adopt", "revert"))
            _check(all(type(x) is Rule for x in self.last[1:]))

    @property
    def previous(self):
        return self.earlier[-1] if self.earlier else None

    def change(self, action, candidate):
        _check(type(candidate) is Rule)
        event = (action, self.active, candidate)
        if action == "hold":
            return Versions(self.active, self.earlier, event)
        if action == "adopt":
            _check(candidate not in (self.active, self.previous))
            return Versions(candidate, self.earlier+(self.active,), event)
        _check(action == "revert" and self.previous is not None)
        return Versions(self.previous, self.earlier[:-1], event)


def tickets(program, pool, state, candidate=None):
    """The proposal phase has no candidate to inspect."""
    hold = state.active.choose(pool)
    new = candidate.choose(pool) if candidate else hold
    old = state.previous.choose(pool) if state.previous else hold
    values = []
    for i, row in enumerate(pool.ranks):
        h, a, r = (int(i in pair) for pair in (hold, new, old))
        value = program.value("sample", h=h, a=a, r=r, b=int(candidate is not None),
                              d=abs(h-a)+abs(h-r), u=Q(sum(x >= 6 for x in row), 6),
                              v=Q(max(row)-min(row), 7))
        values.append(max(1, min(16, int(value))))
    return tuple(values)


def draw(weights, seed):
    """A quarter uniform and three quarters proportional to the product."""
    _check(type(weights) is tuple and len(weights) == 8)
    _check(all(type(x) is int and 1 <= x <= 16 for x in weights))
    _check(type(seed) is int and 0 <= seed < 2**64)
    products = [weights[i]*weights[j] for i,j in PAIRS]
    z, total = sum(products), sum(weights)
    pi = tuple(Q(7*z + 84*x*(total-x), 112*z) for x in weights)
    index = Random(seed).randrange(112*z)
    for pair, score in zip(PAIRS, products):
        index -= z + 84*score
        if index < 0:
            return pair, pi
    raise AssertionError("Incomplete sample space")


@dataclass(frozen=True)
class Request:
    index: int
    phase: str
    pool: Pool
    weights: tuple[int, ...]
    seed: int
    pair: tuple[int, int]
    pi: tuple[Q, ...]


@dataclass(frozen=True)
class Reading:
    request: Request
    labels: tuple[int, int]

    def __post_init__(self):
        _check(type(self.request) is Request and type(self.labels) is tuple)
        _check(len(self.labels) == 2 and all(type(y) is int and y in (0,1) for y in self.labels))
        req = self.request
        _check(type(req.pool) is Pool and draw(req.weights, req.seed) == (req.pair, req.pi))

    def centered(self):
        for i, y in zip(self.request.pair, self.labels):
            yield i, (Q(y)-Q(1, 2))/self.request.pi[i]

    def gain(self, alternative, incumbent):
        """Horvitz-Thompson contrast for a pair of prespecified shortlists."""
        x = alternative.choose(self.request.pool)
        y = incumbent.choose(self.request.pool)
        return sum(weight*(int(i in x)-int(i in y)) for i,weight in self.centered())


def delayed(state, records):
    """Delayed estimates of damage. No ground truth for an unread paper."""
    errors = dict.fromkeys(("e","f","w"), Q())
    if state.last:
        action, base, declined = state.last
        other = declined if action == "hold" else base
        diff = sum(r.gain(other, state.active) for r in records)/len(records)
        errors[dict(adopt="e", hold="f", revert="w")[action]] = max(Q(), diff)
    return errors


def _phase(records, name):
    _check(type(records) is tuple and 0 < len(records) <= 64)
    _check(all(type(r) is Reading and r.request.phase == name for r in records))
    indices = [r.request.index for r in records]
    _check(indices == list(range(indices[0], indices[0]+len(records))))


def propose(program, state, records):
    _phase(records, "proposal")
    err = delayed(state, records)
    support, signals = [], []
    for j, column in enumerate(COLUMNS):
        association = sum((Q(r.request.pool.ranks[i][j], 7)-Q(1,2))*weight
                          for r in records for i,weight in r.centered())/len(records)
        lift = sum(r.gain(column, state.active) for r in records)/len(records)
        fields = dict(j=j+1, q=Q(state.active.weights[j],120),
                      p=Q((state.previous or state.active).weights[j],120),
                      x=association, l=lift, n=len(records), **err)
        support.append(round(1000000*program.value("edit", **fields)))
        signals.append(fields)
    return blend(state.active, tuple(support), 60), signals


def contrast(rule, active, records):
    gains = [r.gain(rule, active) for r in records]
    changes = [set(rule.choose(r.request.pool)) ^ set(active.choose(r.request.pool))
               for r in records]
    covered = sum(len(set(r.request.pair) & changed) for r,changed in zip(records, changes))
    n = len(records)
    return dict(g=sum(gains)/n, c=sum(map(abs, gains))/n,
                v=Q(sum(map(len, changes)), 4*n), m=covered, n=n)


def decide(program, state, candidate, proposal, checks):
    _phase(proposal, "proposal")
    _phase(checks, "check")
    _check(checks[0].request.index == proposal[-1].request.index+1)
    err = delayed(state, proposal)
    alternatives = (candidate, state.previous)
    stats = [contrast(r or state.active, state.active, checks) for r in alternatives]
    best, choice = Q(0), "hold"
    scores = []
    for i, name in enumerate(("adopt", "revert")):
        allowed = (candidate not in (state.active, state.previous) if i == 0
                   else state.previous is not None)
        fields = dict(t=i, z=stats[1-i]["g"], **stats[i], **err)
        score = program.value("gate", **fields) if allowed else None
        scores.append(dict(allowed=allowed, score=score, **fields))
        if allowed and score > best:
            choice, best = name, score
    return state.change(choice, candidate), scores


class Session:
    """One bounded revision from an immutable parent. Start a new session for the next.

    The caller assigns one fresh pool per request. Seeds are assigned before
    any labels arrive. Only the current request can be answered, exactly once.
    """
    def __init__(self, program: Program, state: Versions, *, proposals: int, checks: int,
                 seed: int, sampler: Program | None = None):
        _check(type(state) is Versions and type(program) is Program)
        _check(sampler is None or type(sampler) is Program)
        _check(all(type(x) is int and 1 <= x <= 64 for x in (proposals, checks)))
        _check(type(seed) is int and 0 <= seed < 2**64)
        self.program, self.state = program, state
        self.sampler = sampler or program
        self._split, self._limit = proposals, proposals+checks
        rng = Random(seed)
        self._seeds = tuple(rng.getrandbits(64) for _ in range(self._limit))
        self._pending = None
        self._rows = ()
        self._candidate = None

    @property
    def readings(self):
        return self._rows

    @property
    def candidate(self):
        return self._candidate

    def request(self, pool: Pool) -> Request:
        i = len(self._rows)
        _check(type(pool) is Pool and i < self._limit and self._pending is None)
        w = tickets(self.sampler, pool, self.state, self._candidate)
        seed = self._seeds[i]
        pair, pi = draw(w, seed)
        phase = "proposal" if i < self._split else "check"
        self._pending = Request(i, phase, pool, w, seed, pair, pi)
        return self._pending

    def observe(self, request: Request, labels: tuple[int, int]):
        _check(self._pending is not None and request is self._pending)
        rows = self._rows + (Reading(request, labels),)
        if len(rows) == self._split:
            self._candidate = propose(self.program, self.state, rows)[0]
        self._rows = rows
        self._pending = None

    def finish(self):
        _check(len(self._rows) == self._limit and self._pending is None)
        return decide(self.program, self.state, self._candidate,
                      self._rows[:self._split], self._rows[self._split:])
