"""Exact in-memory verification of the ten choice features and three losses."""

from fractions import Fraction
from math import isqrt


_SCALE = 6_000_000
_UNIT = 1_000_000


def _require(ok):
    if not ok:
        raise ValueError("Invalid program choice calculation")


def _vector(values, n, low, high):
    _require(type(values) is tuple and len(values) == n)
    _require(all(type(x) is int and low <= x <= high for x in values))


def _truth(labels):
    _require(type(labels) is tuple and len(labels) == 2)
    for endpoint in labels:
        _vector(endpoint, 4, 0, 1)
    return tuple(y * _SCALE for endpoint in labels for _ in range(6) for y in endpoint)


def _root(square):
    # Compare the exact radicand with the squared half-integer threshold.
    x = square * _UNIT**2
    floor = isqrt(x.numerator // x.denominator)
    boundary = Fraction((2 * floor + 1)**2, 4)
    return floor + int(x > boundary or (x == boundary and floor % 2 == 1))


def _audit_losses(predictions, truth):
    residuals = [(p-y)**2 for p, y in zip(predictions, truth, strict=True)]
    return [Fraction(sum(residuals[i::4]), 12 * _SCALE**2) for i in range(4)]


def _evidence(base, other, before, after):
    gains = [a-b for a, b in zip(base, other, strict=True)]
    mean = sum(gains) / 4
    sem_squared = sum((g-mean)**2 for g in gains) / 12
    shifts = [p-q for p, q in zip(after, before, strict=True)]
    rms_squared = Fraction(sum(d*d for d in shifts), 48 * _SCALE**2)
    return (round(_UNIT * mean), _root(sem_squared),
            sum(g > 0 for g in gains) * (_UNIT // 4), _root(rms_squared),
            round(Fraction(_UNIT * sum(shifts), 48 * _SCALE)))


def check(audit, future, audit_labels, target_labels, features, losses):
    """Raise ValueError on a shape, feature, or raw squared-error mismatch."""
    for group in (audit, future):
        _require(type(group) is tuple and len(group) == 3)
        for predictions in group:
            _vector(predictions, 48, 0, _SCALE)
    _vector(features, 10, -_UNIT, _UNIT)
    observed = _truth(audit_labels)
    article_loss = [_audit_losses(p, observed) for p in audit]
    pairs = [_evidence(article_loss[0], article_loss[k], future[0], future[k])
             for k in (1, 2)]
    expected = tuple(v for pair in zip(*pairs, strict=True) for v in pair)
    _require(features == expected)

    # Terminal labels have no role above this point.
    _vector(losses, 3, 0, 48 * _SCALE**2)
    terminal = _truth(target_labels)
    _require(losses == tuple(sum((p-y)**2 for p, y in zip(row, terminal, strict=True))
                             for row in future))
