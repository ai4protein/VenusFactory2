"""Learn whether to override a fixed reviewer's bibliographic policy choice.

Each case compares two strategies fixed by the caller. Only closed batches
train the next review. The caller owns case identities, feature extraction,
separation of evidence and retention of a single chronological branch.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction


_DECISIONS = ("reject", "revise", "revert")
_ZERO = Fraction()


def _check_value(value: Fraction, lower: int) -> None:
    if type(value) is not Fraction or not lower <= value <= 1:
        raise ValueError("Expected an exact fraction in the permitted range")


@dataclass(frozen=True, slots=True)
class Case:
    """Approval-time features. Positive margin favors the fixed alternative."""

    key: str
    decision: str
    margin: Fraction
    fragility: Fraction

    def __post_init__(self):
        if type(self.key) is not str or not self.key.strip() or not self.key.isprintable():
            raise ValueError("Expected a nonempty printable case key")
        if type(self.decision) is not str or self.decision not in _DECISIONS:
            raise ValueError("Unknown original decision")
        _check_value(self.margin, -1)
        _check_value(self.fragility, 0)


@dataclass(frozen=True, slots=True)
class _Batch:
    closed: int
    cases: tuple[Case, ...]
    gains: tuple[Fraction, ...]


def _fit(batches: tuple[_Batch, ...], *, shifted: bool):
    """Fit gain minus margin with unit ridge penalty on every coefficient."""
    groups = {kind: [] for kind in _DECISIONS}
    for batch in batches:
        if not batch.cases:
            continue
        weight = Fraction(1, len(batch.cases))
        for case, gain in zip(batch.cases, batch.gains, strict=True):
            groups[case.decision].append((weight, gain - case.margin, case.fragility))

    # Given slope beta, each intercept is offset - loading * beta.
    # Substitute these three equations into the remaining slope equation.
    offset, loading = {}, {}
    numerator, denominator = _ZERO, Fraction(1)
    for kind, rows in groups.items():
        mass, response, feature = Fraction(1), _ZERO, _ZERO
        for i, (weight, residual, f) in enumerate(rows):
            if shifted:
                # Rotate only the feature across the full closed history of this type.
                f = rows[(i + 1) % len(rows)][2]
            mass += weight
            response += weight * residual
            feature += weight * f
            numerator += weight * f * residual
            denominator += weight * f * f
        offset[kind] = response / mass
        loading[kind] = feature / mass
        numerator -= feature * offset[kind]
        denominator -= feature * loading[kind]

    beta = numerator / denominator
    intercept = {k: offset[k] - loading[k] * beta for k in _DECISIONS}
    return offset, intercept, beta


@dataclass(frozen=True, slots=True)
class History:
    """Immutable sequence. Empty batches advance time without contributing weight."""

    _batches: tuple[_Batch, ...] = field(default=(), init=False, repr=False)

    def lock(self, period: int, cases: tuple[Case, ...]) -> _Ticket:
        """Bind the original choices and their alternatives before follow-up."""
        return _Ticket(self, period, cases)


@dataclass(frozen=True, slots=True)
class _Ticket:
    _parent: History
    _period: int
    _cases: tuple[Case, ...]

    def __post_init__(self):
        if type(self._parent) is not History:
            raise ValueError("Expected a review history")
        prior = self._parent._batches
        if (type(self._period) is not int or self._period < 0
                or (prior and self._period <= prior[-1].closed)):
            raise ValueError("Review must follow all previous outcomes")
        if type(self._cases) is not tuple or any(type(c) is not Case for c in self._cases):
            raise ValueError("Expected a tuple of approval cases")
        seen = {c.key for batch in prior for c in batch.cases}
        for case in self._cases:
            if case.key in seen:
                raise ValueError("Repeated approval case")
            seen.add(case.key)

    @property
    def predictions(self) -> tuple[dict[str, Fraction], ...]:
        """Fresh score dictionaries in input order. Override only for a positive score."""
        prior = self._parent._batches
        offsets, intercept, beta = _fit(prior, shifted=False)
        _, control, shifted_beta = _fit(prior, shifted=True)
        return tuple({
            "original": _ZERO,
            "margin": c.margin,
            "type": c.margin + offsets[c.decision],
            "full": c.margin + intercept[c.decision] + beta * c.fragility,
            "shifted": c.margin + control[c.decision] + shifted_beta * c.fragility,
        } for c in self._cases)

    def close(self, period: int, gains: tuple[Fraction, ...]) -> History:
        """Record the later alternative-minus-original gains, including unchosen ones."""
        if type(period) is not int or period <= self._period:
            raise ValueError("Follow-up must be later than approval")
        if type(gains) is not tuple or len(gains) != len(self._cases):
            raise ValueError("Expected one follow-up gain per approval case")
        for gain in gains:
            _check_value(gain, -1)
        batch = _Batch(period, self._cases, gains)
        result = History()
        object.__setattr__(result, "_batches", self._parent._batches + (batch,))
        return result
