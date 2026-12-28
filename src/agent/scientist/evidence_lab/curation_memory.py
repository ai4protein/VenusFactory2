"""Compile a fixed literature approval history without retaining its rows.

The historical fields depend only on the original screen winner. This
optimization is exact for a fixed bank. A different bank requires recompiling.
Optional suppression is for diagnostic replay, never automatic deployment.
"""
from dataclasses import dataclass, field
from fractions import Fraction

from .curation_gate import Gate, features
from .offline_replay import _evaluate

_ROW_FIELDS = frozenset(("h", "a", "r", "x", "y", "w"))


@dataclass(frozen=True, slots=True, init=False)
class ApprovalMemory:
    """Three immutable historical summaries sharing no article-level data."""

    _strata: tuple[tuple[tuple[str, Fraction], ...], ...] = field(repr=False)
    excluded: int | None

    def __init__(self, history: list, *, exclude: int | None = None):
        if exclude is not None and (type(exclude) is not int or exclude not in (1, 2)):
            raise ValueError("Can only suppress adoption (1) or reversion (2)")
        # Validate every cost, including the entries about to be suppressed.
        features([0, 0, 0], history)
        columns = set()
        if exclude is not None:
            suffix = "a" if exclude == 1 else "r"
            columns = {key + suffix for key in "mbefgu"}
            # Missed opportunities of the other switch can indirectly use
            # the excluded audit when the excluded switch won the initial screen.
            history = [[screen, [audit[0] if i == exclude else v for i, v in enumerate(audit)]]
                       for screen, audit in history]
        summaries = []
        for w in range(3):
            representative = [int(j != w) for j in range(3)]
            values = features(representative, history)
            summaries.append(tuple((k, Fraction() if k in columns else v)
                                   for k, v in sorted(values.items()) if k not in _ROW_FIELDS))
        object.__setattr__(self, "_strata", tuple(summaries))
        object.__setattr__(self, "excluded", exclude)

    def variables(self, screen: list[int]) -> dict[str, Fraction]:
        """Make a fresh row from screening costs and the stored summary."""
        current = features(screen, [])
        current.update(self._strata[int(current["w"])])
        return current

    def choose(self, program: Gate, screen: list[int]) -> int:
        if type(program) is not Gate:
            raise ValueError("Expected an approved arithmetic rule")
        values = self.variables(screen)
        scores = (Fraction(), _evaluate(program.adopt, values), _evaluate(program.revert, values))
        return scores.index(max(scores))
