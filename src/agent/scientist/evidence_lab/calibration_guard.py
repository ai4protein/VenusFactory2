"""Offline stability checks for decisions after four completed examples.

Calibration always replays the original rule. The guard affects target votes
only. Callers keep support and targets disjoint and score outcomes separately.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction

from .calibrated_review import calibrate
from .offline_replay import Rule, State, _positive
from .paired_review import Observation, _check_score


@dataclass(frozen=True, slots=True)
class Vote:
    """The reduced votes omit support examples 0 through 3 in that order."""

    cold: bool
    warm: bool
    reduced: tuple[bool, ...]

    def __post_init__(self):
        if (type(self.cold) is not bool or type(self.warm) is not bool
                or type(self.reduced) is not tuple or len(self.reduced) != 4
                or any(type(x) is not bool for x in self.reduced)):
            raise ValueError("Expected two reference votes and four reduced votes")

    @property
    def stable(self) -> bool:
        """Use the cold decision unless all four reductions confirm the warm vote."""
        return self.warm if self.reduced.count(self.warm) == 4 else self.cold

    @property
    def majority(self) -> bool:
        """Use the cold decision unless at least three reductions confirm the warm vote."""
        return self.warm if self.reduced.count(self.warm) >= 3 else self.cold


@dataclass(frozen=True, slots=True, init=False)
class Prepared:
    """Six fixed calibration states shared across independent targets."""

    _states: tuple[State, ...]

    def __init__(self, rule: Rule, support: tuple[Observation, ...]):
        if type(support) is not tuple or len(support) != 4:
            raise ValueError("Expected four completed calibration examples")
        # calibrate validates the rule, observation types and unique support keys.
        cold = calibrate(rule, ())
        warm = calibrate(rule, support)
        reduced = tuple(calibrate(rule, support[:i] + support[i+1:]) for i in range(4))
        object.__setattr__(self, "_states", (cold, warm, *reduced))

    def observe(self, signals: tuple[Fraction, Fraction]) -> Admission:
        """Seal the entry votes using just the two prefix signals."""
        return Admission(self, signals)


@dataclass(frozen=True, slots=True)
class Admission:
    """An entry decision awaiting the trial difference for a forced keep vote."""

    _prepared: Prepared
    _signals: tuple[Fraction, Fraction]
    entry: Vote = field(init=False)

    def __post_init__(self):
        if (type(self._prepared) is not Prepared or type(self._signals) is not tuple
                or len(self._signals) != 2):
            raise ValueError("Expected a prepared guard and a pair of prefix signals")
        x, y = self._signals
        _check_score(x)
        _check_score(y)
        values = tuple(_positive(s.program.entry, s.history, x, y) for s in self._prepared._states)
        object.__setattr__(self, "entry", Vote(values[0], values[1], values[2:]))

    def trial(self, t: Fraction) -> Vote:
        """Evaluate retention independently, including for declined entries."""
        _check_score(t)
        x, y = self._signals
        values = tuple(_positive(s.program.keep, s.history, x, y, t) for s in self._prepared._states)
        return Vote(values[0], values[1], values[2:])


def freeze(rule: Rule, support: tuple[Observation, ...]) -> Prepared:
    """Replay the ordered supports once, then reuse the prepared guard."""
    return Prepared(rule, support)
