"""Offline, bounded choice among three bibliographic review programs."""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import json

from .offline_replay import _data, _evaluate, _literal, _unique
from .return_policy import _expression


# Each pair is install, restore relative to keep. First the mean gain, SEM
# and win fraction on previous audits, then RMS and signed prediction shifts.
FIELDS = ("a", "r", "s", "t", "w", "v", "d", "e", "x", "y")
_ACTIONS = ("install", "restore")
_SCALE = 1_000_000


@dataclass(frozen=True, slots=True, init=False)
class Selector:
    """Two fixed expressions. The caller supplies ten signed millionths."""

    install: tuple | Fraction | str
    restore: tuple | Fraction | str

    def __init__(self, obj):
        if (type(obj) is not dict or len(obj) != 2
                or any(type(k) is not str for k in obj) or set(obj) != set(_ACTIONS)):
            raise ValueError("Expected only install and restore expressions")
        for key in _ACTIONS:
            object.__setattr__(self, key, _expression(obj[key], FIELDS)[0])

    def export(self):
        """Return a detached JSON representation."""
        return dict(install=_data(self.install), restore=_data(self.restore))

    @classmethod
    def decode(cls, fields):
        """Read just the two expression strings, accepting bare field names."""
        if type(fields) is not dict:
            raise ValueError("Expected a dictionary of response fields")
        parsed = {}
        for key in _ACTIONS:
            text = fields.get(key)
            if type(text) is not str or not 0 < len(text) <= 2400:
                raise ValueError("Invalid expression text")
            text = text.strip()
            try:
                parsed[key] = text if text in FIELDS else json.loads(
                    text, object_pairs_hook=_unique, parse_int=_literal,
                    parse_float=_literal, parse_constant=_literal)
            except RecursionError as exc:
                raise ValueError("Excessive nesting") from exc
        return cls(parsed)

    def choose(self, features):
        """Return 0, 1 or 2. Tie order is keep, install, restore."""
        if (type(features) is not tuple or len(features) != len(FIELDS)
                or any(type(x) is not int or not -_SCALE <= x <= _SCALE for x in features)):
            raise ValueError("Expected ten integers in signed millionths")
        values = {k: Fraction(x, _SCALE) for k, x in zip(FIELDS, features, strict=True)}

        def score(tree):
            return round(_SCALE * max(-1, min(1, _evaluate(tree, values))))

        scores = (0, score(self.install), score(self.restore))
        return scores.index(max(scores))
