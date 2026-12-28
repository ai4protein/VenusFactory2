"""Offline two-stage rank selection and an explicit stack of decision programs.

Only the two reviewed support pools and terminal permutations enter choose().
The returned action contains no terminal outcome and is immutable.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction as F
from functools import lru_cache
import json

from .offline_replay import _data, _evaluate, _literal, _unique
from .return_policy import _expression

NAMES = {"mix": "x a i w b c l", "gate": "u v d a l r s"}
ACTIONS = ("accept", "retain", "rollback")
MOVES = ("install", "keep", "restore")
PREDICTIONS = ("yield", "adoption", "refusal", "reversal", "regret")


def check(ok):
    if not ok:
        raise ValueError("Invalid offline revision")


@dataclass(frozen=True, init=False, slots=True)
class Program:
    mix: tuple | str | F
    gate: tuple | str | F

    def __init__(self, obj):
        check(type(obj) is dict and obj.keys() == NAMES.keys())
        for k, fields in NAMES.items():
            node, _ = _expression(obj[k], set(fields.split()))
            object.__setattr__(self, k, node)

    @classmethod
    def decode(cls, fields):
        values = {}
        for k in NAMES:
            value = fields[k].strip()
            check(0 < len(value) <= 2400)
            values[k] = value if value in NAMES[k].split() else json.loads(
                value, object_pairs_hook=_unique, parse_int=_literal,
                parse_float=_literal, parse_constant=_literal)
        return cls(values)

    def export(self):
        return {k:_data(getattr(self,k)) for k in NAMES}


START = Program({"mix":["add",1,"x"],"gate":"v"})


@dataclass(frozen=True, slots=True)
class Stack:
    current: Program = START
    older: tuple[Program, ...] = ()

    def __post_init__(self):
        check(type(self.current) is Program and type(self.older) is tuple)
        check(all(type(p) is Program for p in self.older))

    @property
    def previous(self):
        return self.older[-1] if self.older else None

    def revise(self, choice, candidate):
        check(choice in MOVES and type(candidate) is Program)
        if choice == "install":
            check(candidate != self.current)
            return Stack(candidate, self.older+(self.current,))
        if choice == "restore":
            check(self.previous is not None)
            return Stack(self.previous, self.older[:-1])
        return self


def validate(ranks, labels=None):
    check(type(ranks) in (tuple,list) and len(ranks)==4)
    for order in ranks:
        check(type(order) in (tuple,list) and len(order)==8)
        check(all(type(x) is int for x in order) and set(order)==set(range(8)))
    if labels is not None:
        check(type(labels) in (tuple,list) and len(labels)==8)
        check(all(type(x) is int and x in (0,1) for x in labels))


def hits(pair, y):
    return y[pair[0]] + y[pair[1]]


def blend(ranks, weights):
    score = [0]*8
    for w, order in zip(weights, ranks, strict=True):
        for j, i in enumerate(order):
            score[i] += w*(7-j)
    return tuple(sorted(range(8), key=lambda i:-score[i])[:2])


def overlap(first, second):
    return len(set(first).intersection(second))


def agreement(pair, ranks):
    return sum(overlap(pair, row[:2]) for row in ranks)


@lru_cache(maxsize=65536)
def _mix(expr,x,a,i,k):
    flags = {name:F(j==k) for j,name in enumerate("wbcl")}
    score = _evaluate(expr,dict(x=F(x),a=F(a,4),i=F(i),**flags))
    return max(0,min(16,int(score+F(1,2))))


@lru_cache(maxsize=65536)
def _gate(expr,u,v,d,a,l,r,s):
    return _evaluate(expr,dict(u=F(u),v=F(v),d=F(d),a=F(a,4),l=F(l),r=F(r),s=F(s)))


@dataclass(frozen=True, slots=True)
class Choice:
    action: str
    current: tuple
    proposal: tuple | None
    previous: tuple | None
    weights: tuple
    evidence: tuple

    def pair(self):
        return dict(accept=self.proposal, retain=self.current, rollback=self.previous)[self.action]


def choose(program, feedback, check_pool, terminal):
    """A support pool is (four ordered permutations, eight labels)."""
    check(type(program) is Program)
    for pool in (feedback,check_pool):
        check(type(pool) in (tuple,list) and len(pool)==2 and pool[1] is not None)
        validate(*pool)
    validate(terminal)
    first, y = feedback
    second, z = check_pool
    ranksets = (first, second, terminal)
    support = tuple(hits(row[:2],y) for row in first)
    active = 2 if support[2]>support[0] else 0
    column = lambda j: tuple(tuple(r[j][:2]) for r in ranksets)
    current = column(active)
    previous = column(0) if active else None
    weights = tuple(_mix(program.mix,support[j],agreement(first[j][:2],first),j==active,j)
                    for j in range(4))
    # A duplicate installed or displaced column is not a new candidate.
    eligible = any(w and j not in (0,active) for j,w in enumerate(weights))
    if active and weights[0] and weights[active]:
        eligible = True
    proposal = tuple(blend(r, weights) for r in ranksets) if eligible else None
    best, action, evidence = F(0), "retain", []
    for name, option in (("accept",proposal),("rollback",previous)):
        if option is None:
            evidence.append(None)
            continue
        pair = option[2]
        arguments = (
            hits(option[0],y)-hits(current[0],y),
            hits(option[1],z)-hits(current[1],z),
            2-overlap(pair,current[2]),
            agreement(pair,terminal)-agreement(current[2],terminal),
            overlap(pair,terminal[3][:2])-overlap(current[2],terminal[3][:2]),
            int(name=="rollback"), int(active==2))
        value = _gate(program.gate,*arguments)
        evidence.append(arguments)
        if value>best:
            best, action = value,name
    return Choice(action,current[2],proposal and proposal[2],previous and previous[2],
                  weights,tuple(evidence))
