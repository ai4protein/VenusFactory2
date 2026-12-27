"""Offline threshold updates from completed matched decisions.

This module handles signed differences in hits for pairs with ten slots per
stage. It does not execute model code, select a deployment or call a service.
A writer supplies three bounded integer expressions, one for each threshold.
Fit on completed offers before opening the next comparison. The caller keeps
calibration and evaluation cases disjoint and freezes the returned Policy.
"""
from __future__ import annotations

from dataclasses import dataclass
import json

from .sequential_review import Policy, Result

_FEATURES = frozenset("n seen miss harm misses harms up down avg signal cross fit".split())
_ARITY = {"abs": 1, "neg": 1, "add": 2, "sub": 2, "mul": 2, "div": 2,
          "max": 2, "min": 2, "pos": 3}
_SLOTS = 10


def _freeze(raw):
    if type(raw) is list:
        return tuple(_freeze(x) for x in raw)
    return raw


def _size(node, depth=1):
    if depth > 8:
        raise ValueError("Revision depth exceeds eight")
    if type(node) is int and -100 <= node <= 100:
        return 1
    if type(node) is str and node in _FEATURES:
        return 1
    if (type(node) is not tuple or not node or type(node[0]) is not str
            or len(node) != 1 + _ARITY.get(node[0], -1)):
        raise ValueError("Unknown threshold expression")
    return 1 + sum(_size(arg, depth+1) for arg in node[1:])


def _clip(value):
    return max(-100, min(100, value))


def _div(a, b):
    if not b:
        return 0
    whole = abs(a) // abs(b)
    return -whole if a*b < 0 else whole


def _evaluate(node, context):
    if type(node) is int:
        return node
    if type(node) is str:
        return _clip(context[node])
    op, *args = node
    a = _evaluate(args[0], context)
    if op == "abs":
        return abs(a)
    if op == "neg":
        return -a
    if op == "pos":
        return _evaluate(args[1] if a > 0 else args[2], context)
    b = _evaluate(args[1], context)
    if op == "add":
        return _clip(a+b)
    if op == "sub":
        return _clip(a-b)
    if op == "mul":
        return _clip(a*b)
    if op == "div":
        return _div(a, b)
    return min(a, b) if op == "min" else max(a, b)


def _observations(history, j, fitted):
    """Separate the cost of votes actually reached from shadow opportunities."""
    n = len(history)
    scores = [sum(r.prefix[:j+1]) for r in history]
    values = [r.advantages[j] for r in history]
    errors = [tuple(r.losses.values())[2*j:2*j+2] for r in history]
    missed, harmful = zip(*errors, strict=True)
    return dict(
        n=n, seen=sum(all(r.review.votes[:j]) for r in history),
        miss=sum(missed), harm=sum(harmful),
        misses=sum(v > 0 for v in missed), harms=sum(v > 0 for v in harmful),
        up=sum(max(0, v) for v in values), down=sum(max(0, -v) for v in values),
        avg=_div(sum(values), n), signal=_div(sum(scores), n),
        cross=sum(((x > 0) - (x < 0))*v for x, v in zip(scores, values, strict=True)),
        fit=fitted.cuts[j],
    )


@dataclass(frozen=True, slots=True)
class Revision:
    """An immutable update from prior decisions to trial, install and retain cuts.

    At each stage advance only if cumulative evidence exceeds the learned cut.
    A larger cut is more conservative. Each operand and result lies in
    [-100,100]. Division truncates towards zero and yields zero on a zero
    divisor. The three arguments to pos are a condition and its positive
    and nonpositive branches. The only accepted input is a numerical tree.
    """

    expressions: tuple

    def __post_init__(self):
        if type(self.expressions) is not tuple or len(self.expressions) != 3:
            raise ValueError("Provide exactly three rules")
        for node in self.expressions:
            if _size(node) > 63:
                raise ValueError("Each threshold may use at most 63 nodes")

    @classmethod
    def from_json(cls, text: str) -> Revision:
        if type(text) is not str or not 1 <= len(text) <= 8000:
            raise ValueError("Provide a bounded JSON expression")
        try:
            return cls(_freeze(json.loads(text)))
        except RecursionError as exc:
            raise ValueError("Revision nesting is too deep") from exc

    def fit(self, history: tuple[Result, ...]) -> Policy:
        """Use up to 64 complete comparisons, with one result per opportunity.

        A new study always starts at the same default. With history, compute
        each adjustment on the same prefix of completed comparisons. The
        actual error record comes from each historical rule. The fit variable
        is the standard calibration of the common default on all those pairs.
        """
        if (type(history) is not tuple or len(history) > 64
                or any(type(r) is not Result for r in history)
                or len({r.key.case for r in history}) != len(history)
                or any(abs(x) > _SLOTS for r in history for x in (*r.prefix, r.follow_up))):
            raise ValueError("Expected unique completed ten-slot comparisons")
        initial = Policy()
        if not history:
            return initial
        fitted = initial.calibrate(history)
        cuts = tuple(_evaluate(expr, _observations(history, j, fitted))
                     for j, expr in enumerate(self.expressions))
        return Policy(cuts=cuts)
