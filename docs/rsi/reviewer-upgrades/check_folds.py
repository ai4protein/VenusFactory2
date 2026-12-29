"""Independent verification of four leave-one-article-out review vectors."""

from decimal import Context, Decimal, ROUND_HALF_EVEN, localcontext
from fractions import Fraction


_P = 6_000_000
_M = 1_000_000


def _matrix(rows, height, width, low, high):
    if type(rows) not in (list, tuple) or len(rows) != height:
        raise ValueError("invalid matrix height")
    for row in rows:
        if type(row) not in (list, tuple) or len(row) != width:
            raise ValueError("invalid matrix width")
        if any(type(v) is not int or not low <= v <= high for v in row):
            raise ValueError("out-of-range or noninteger value")


def _root(x):
    # Scale the squared value before division so an exact half-unit root
    # has a terminating decimal radicand. The fixed input grids bound the
    # denominators of both squared statistics far below 80 digits.
    with localcontext(Context(prec=80, rounding=ROUND_HALF_EVEN)):
        square = Decimal(x.numerator * _M**2) / Decimal(x.denominator)
        return int(square.sqrt().to_integral_value(rounding=ROUND_HALF_EVEN))


def verify(audit, future, labels, folds):
    """Check both challengers against keep. Future labels have no input here."""
    _matrix(audit, 3, 48, 0, _P)
    _matrix(future, 3, 48, 0, _P)
    _matrix(labels, 2, 4, 0, 1)
    _matrix(folds, 4, 10, -_M, _M)

    # Six contexts per endpoint. Average within each article before
    # calculating the paired standard error and the fraction of wins.
    truth = [label * _P for endpoint in labels for _ in range(6) for label in endpoint]
    errors = [[(p - y)**2 for p, y in zip(row, truth, strict=True)] for row in audit]
    for role in (1, 2):
        gains = [Fraction(sum(errors[0][i::4]) - sum(errors[role][i::4]), 12 * _P**2)
                 for i in range(4)]
        shifts = [b - a for a, b in zip(future[0], future[role], strict=True)]
        rms = _root(Fraction(sum(d*d for d in shifts), 48 * _P**2))
        signed = round(Fraction(_M * sum(shifts), 48 * _P))
        for omit, row in enumerate(folds):
            sample = gains[:omit] + gains[omit + 1:]
            mean = sum(sample) / 3
            variance = sum((g - mean)**2 for g in sample) / 2
            wins = Fraction(sum(g > 0 for g in sample), 3)
            expected = (round(_M * mean), _root(variance / 3), round(_M * wins), rms, signed)
            if tuple(row[role - 1::2]) != expected:
                raise ValueError(f"incorrect fold {omit} for role {role}")
