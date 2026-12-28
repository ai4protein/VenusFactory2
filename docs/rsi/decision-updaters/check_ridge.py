"""Reference weighted ridge fit using streaming Givens rotations."""

from math import fsum, hypot, isfinite, sqrt
from numbers import Number


def _real(value):
    if type(value) is bool or not isinstance(value, Number):
        raise ValueError("Expected a real number")
    try:
        result = float(value)
    except (TypeError, OverflowError) as exc:
        raise ValueError("Expected a finite real number") from exc
    if not isfinite(result):
        raise ValueError("Expected a finite real number")
    return result


def reference(samples) -> list[float]:
    """Solve the eight-column augmented least squares problem without X'X."""
    if type(samples) is not list:
        raise ValueError("Expected a list of samples")

    # The eight penalty rows already form an upper triangle. Column 8
    # carries the right-hand side through the same orthogonal rotations.
    r = [[0.0] * 9 for _ in range(8)]
    for k in range(8):
        r[k][k] = sqrt(0.5 if k == 0 else 2.0)

    for sample in samples:
        if type(sample) not in (list, tuple) or len(sample) != 3:
            raise ValueError("Expected features, credit and weight")
        x, y, weight = sample
        if type(x) not in (list, tuple) or len(x) != 8:
            raise ValueError("Expected eight features")
        w = _real(weight)
        if w <= 0 or x[0] != 1:
            raise ValueError("Expected a positive weight and unit intercept")
        scale = sqrt(w)
        row = [scale * _real(v) for v in (*x, y)]
        if not all(map(isfinite, row)):
            raise ValueError("Scaled row exceeds floating-point range")

        for k, top in enumerate(r):
            if not row[k]:
                continue
            length = hypot(top[k], row[k])
            if not isfinite(length):
                raise ValueError("Factor exceeds floating-point range")
            c, s = top[k] / length, row[k] / length
            top[k] = length
            for j in range(k + 1, 9):
                a, b = top[j], row[j]
                top[j] = c * a + s * b
                row[j] = c * b - s * a

    beta = [0.0] * 8
    for i in reversed(range(8)):
        try:
            residual = fsum([r[i][8]] + [-r[i][j] * beta[j] for j in range(i + 1, 8)])
        except OverflowError as exc:
            raise ValueError("Residual exceeds floating-point range") from exc
        beta[i] = residual / r[i][i]
        if not isfinite(beta[i]):
            raise ValueError("Solution exceeds floating-point range")
    return beta
