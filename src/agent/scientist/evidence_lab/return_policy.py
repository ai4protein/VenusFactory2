"""Offline two-stage rules for paired journal coverage forecasts.

An offer sees the first two triplets. A return decision sees the third.
Only completed support examples can contribute fourth-triplet feedback.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction as Q
import json

from .offline_replay import _ARITY, _Tree, _data, _evaluate, _freeze, _literal, _unique


_OFFER = frozenset(("x", "y", "r", "c"))
_RESTORE = _OFFER.union(("q", "t", "b", "d", "n", "m", "bias", "rate", "miss", "wrong"))
_ZERO = Q()


def _expression(node, names, depth=1, remaining=48):
    if depth > 8 or remaining < 1:
        raise ValueError("Expression exceeds depth or size limit")
    if type(node) in (int, float):
        return _freeze(node, depth, remaining)
    if type(node) is str and node in names:
        return node, remaining - 1
    if (type(node) is not list or not node or type(node[0]) is not str
            or _ARITY.get(node[0]) != len(node)-1):
        raise ValueError("Invalid expression or unavailable variable")
    remaining -= 1
    children = []
    for child in node[1:]:
        tree, remaining = _expression(child, names, depth+1, remaining)
        children.append(tree)
    return (node[0], *children), remaining


@dataclass(frozen=True, slots=True, init=False)
class Program:
    """Bounded arithmetic with a separate variable set for each checkpoint."""

    offer: _Tree
    restore: _Tree

    def __init__(self, data: dict):
        if (type(data) is not dict or any(type(k) is not str for k in data)
                or set(data) != {"offer", "restore"}):
            raise ValueError("Expected only offer and restore expressions")
        object.__setattr__(self, "offer", _expression(data["offer"], _OFFER)[0])
        object.__setattr__(self, "restore", _expression(data["restore"], _RESTORE)[0])

    @classmethod
    def parse(cls, compact_json: str) -> Program:
        if type(compact_json) is not str or not 0 < len(compact_json) <= 8000:
            raise ValueError("Invalid program text")
        try:
            data = json.loads(compact_json, object_pairs_hook=_unique, parse_int=_literal,
                              parse_float=_literal, parse_constant=_literal)
        except RecursionError as exc:
            raise ValueError("Excessive nesting") from exc
        return cls(data)

    def to_data(self) -> dict:
        return dict(offer=_data(self.offer), restore=_data(self.restore))


def _rate(count):
    if type(count) is not int or not 0 <= count <= 3:
        raise ValueError("Expected an integer triplet count from zero to three")
    return Q(count, 3)


def _gap(p, q, rate):
    """Mean Brier loss at p minus mean Brier loss at q."""
    return (p - q) * (p + q - 2*rate)


@dataclass(frozen=True, slots=True)
class Decision:
    """The selected baseline, return advantage, score and final forecast."""

    b: Q
    d: Q
    score: Q
    restore: bool
    prediction: Q


@dataclass(frozen=True, slots=True)
class _Totals:
    """Sufficient statistics for one sign of the observed screening advantage."""

    n: int = 0
    gain: Q = _ZERO
    residual: Q = _ZERO
    hits: Q = _ZERO
    missed: Q = _ZERO
    harmful: Q = _ZERO

    def fields(self):
        den = self.n or 1
        return dict(n=Q(self.n), m=self.gain/den, bias=self.residual/den,
                    rate=self.hits/den, miss=self.missed/den, wrong=self.harmful/den)

    def append(self, decision, gain, rate):
        miss = gain if not decision.restore and gain > 0 else _ZERO
        wrong = -gain if decision.restore and gain < 0 else _ZERO
        return _Totals(self.n+1, self.gain+gain, self.residual+gain-decision.d,
                       self.hits+rate, self.missed+miss, self.harmful+wrong)


@dataclass(frozen=True, slots=True)
class Prepared:
    """Fixed calibration shared by all subsequent, independent target forecasts."""

    _program: Program
    _fixed: str
    _totals: tuple[_Totals, _Totals] = field(default=(_Totals(), _Totals()), init=False)

    def __post_init__(self):
        if type(self._program) is not Program:
            raise ValueError("Expected a return program")
        if type(self._fixed) is not str or self._fixed not in ("own", "recent", "shrink"):
            raise ValueError("Unknown offer control")

    def begin(self, x_count: int, y_count: int) -> Pending:
        return Pending(self, x_count, y_count)


@dataclass(frozen=True, slots=True)
class Pending:
    """Two prefix counts and three forecasts fixed before screening."""

    _state: Prepared
    _x: int
    _y: int
    r: Q = field(init=False)
    c: Q = field(init=False)
    q: Q = field(init=False)

    def __post_init__(self):
        if type(self._state) is not Prepared:
            raise ValueError("Expected a frozen calibration")
        x, y = _rate(self._x), _rate(self._y)
        r, c = Q(self._x+1, 5), Q(self._x+self._y+1, 8)
        if self._state._fixed == "recent":
            q = Q(self._y+1, 5)
        elif self._state._fixed == "shrink":
            q = Q(self._x+self._y+2, 10)
        else:
            raw = _evaluate(self._state._program.offer, dict(x=x, y=y, r=r, c=c))
            value = min(Q(1), max(_ZERO, raw))
            q = Q(int(120*value + Q(1, 2)), 120)
        object.__setattr__(self, "r", r)
        object.__setattr__(self, "c", c)
        object.__setattr__(self, "q", q)

    def screen(self, t_count: int) -> Decision:
        t = _rate(t_count)
        b = self.q if _gap(self.q, self.c, t) < 0 else self.c
        d = _gap(b, self.r, t)
        fields = self._state._totals[d > 0].fields()
        fields.update(x=Q(self._x, 3), y=Q(self._y, 3), r=self.r, c=self.c,
                      q=self.q, t=t, b=b, d=d)
        score = _evaluate(self._state._program.restore, fields)
        restore = score > 0
        return Decision(b, d, score, restore, self.r if restore else b)


def freeze(program: Program, support: tuple[tuple[int, int, int, int], ...],
           *, fixed: str = "own") -> Prepared:
    """Replay up to 32 ordered supports, closing each before starting the next."""
    if type(support) is not tuple or len(support) > 32:
        raise ValueError("Expected up to 32 completed triplet sequences")
    state = Prepared(program, fixed)
    for row in support:
        if type(row) is not tuple or len(row) != 4:
            raise ValueError("Expected four triplet counts")
        pending = state.begin(row[0], row[1])
        decision = pending.screen(row[2])
        rate = _rate(row[3])
        gain = _gap(decision.b, pending.r, rate)
        totals = list(state._totals)
        sign = decision.d > 0
        totals[sign] = totals[sign].append(decision, gain, rate)
        state = Prepared(program, fixed)
        object.__setattr__(state, "_totals", tuple(totals))
    return state
