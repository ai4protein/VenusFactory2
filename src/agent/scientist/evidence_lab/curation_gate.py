"""Offline three-way approval from a screen and completed paired checks.

Loss columns are ordered hold, adopt, revert. The caller supplies only
previously closed comparisons and keeps their audits separate from the
current screen. No action changes the supplied history.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import json

from .offline_replay import _Tree, _data, _evaluate, _literal, _unique
from .return_policy import _expression


_SCALE = 1_000_000
_MATCHED = ("ma", "mr", "ba", "br", "ea", "er", "fa", "fr")
_GLOBAL = ("ga", "gr", "ua", "ur")
_NAMES = frozenset(("h", "a", "r", "x", "y", "w", "n", *_MATCHED, *_GLOBAL))


def _check(losses):
    if (type(losses) is not list or len(losses) != 3
            or any(type(v) is not int or not 0 <= v <= _SCALE for v in losses)):
        raise ValueError("Expected three integer losses in millionths")


def features(screen: list[int], history: list[list[list[int]]]) -> dict[str, Fraction]:
    """Return exact features, matching on the original lowest-loss screen.

    Each conditional mean includes all matches, including zero error costs.
    The winner index and match count are unscaled. All other values use
    Brier units, with positive gains favoring a change over holding.
    """
    _check(screen)
    if type(history) is not list:
        raise ValueError("Expected a list of completed comparisons")
    winner = screen.index(min(screen))
    matched = 0
    totals = dict.fromkeys(_MATCHED + _GLOBAL, 0)
    for pair in history:
        if type(pair) is not list or len(pair) != 2:
            raise ValueError("Expected one screen and one audit per comparison")
        prior, audit = pair
        _check(prior)
        _check(audit)
        chosen = prior.index(min(prior))
        matched += int(chosen == winner)
        for j, suffix in ((1, "a"), (2, "r")):
            gain = audit[0] - audit[j]
            residual = gain - (prior[0] - prior[j])
            totals["g"+suffix] += gain
            totals["u"+suffix] += residual
            if chosen == winner:
                totals["m"+suffix] += gain
                totals["b"+suffix] += residual
                if chosen == j:
                    totals["e"+suffix] += max(0, -gain)
                else:
                    totals["f"+suffix] += max(0, audit[chosen] - audit[j])

    h, a, r = (Fraction(v, _SCALE) for v in screen)
    result = dict(h=h, a=a, r=r, x=h-a, y=h-r, w=Fraction(winner), n=Fraction(matched))
    for fields, count in ((_MATCHED, matched), (_GLOBAL, len(history))):
        for name in fields:
            result[name] = Fraction(totals[name], _SCALE * (count or 1))
    return result


@dataclass(frozen=True, slots=True, init=False)
class Gate:
    """Bounded score expressions for adoption and reversion. Holding scores zero."""

    adopt: _Tree
    revert: _Tree

    def __init__(self, data: dict):
        if (type(data) is not dict or any(type(k) is not str for k in data)
                or set(data) != {"adopt", "revert"}):
            raise ValueError("Expected only adopt and revert expressions")
        object.__setattr__(self, "adopt", _expression(data["adopt"], _NAMES)[0])
        object.__setattr__(self, "revert", _expression(data["revert"], _NAMES)[0])

    @classmethod
    def parse(cls, text: str) -> Gate:
        if type(text) is not str or not 0 < len(text) <= 8000:
            raise ValueError("Invalid gate text")
        try:
            data = json.loads(text, object_pairs_hook=_unique, parse_int=_literal,
                              parse_float=_literal, parse_constant=_literal)
        except RecursionError as exc:
            raise ValueError("Excessive nesting") from exc
        return cls(data)

    def to_data(self) -> dict:
        return dict(adopt=_data(self.adopt), revert=_data(self.revert))

    def choose(self, screen: list[int], history: list[list[list[int]]]) -> int:
        """Maximize the score, breaking ties in hold, adopt, revert order."""
        values = features(screen, history)
        scores = (Fraction(), _evaluate(self.adopt, values), _evaluate(self.revert, values))
        return scores.index(max(scores))
