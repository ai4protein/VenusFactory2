"""Raw and question-weighted ridge comparators for anonymous bibliographies."""
from fractions import Fraction
from math import lcm

import numpy as np

from features import FIELDS, M, MAX
from tally import need


_WIDTH = len(FIELDS) + 1  # Intercept first.
_PENALTIES = (100, 1000, 10000)  # MAX squared times the three penalties.
_INT64 = int(np.iinfo(np.int64).max)


def _slopes(system, penalty):
    """Solve the integer normal equations, rounding only the final slopes."""
    a = [row.copy() for row in system]
    for j in range(1, _WIDTH):
        a[j][j] += penalty

    # Fraction-free elimination. Ridge and a nonempty intercept column
    # make the system positive definite, so every leading pivot is positive.
    previous = 1
    for i, pivot in enumerate(a[:-1]):
        for row in a[i + 1:]:
            for j in range(i + 1, _WIDTH + 1):
                row[j] = (pivot[i] * row[j] - row[i] * pivot[j]) // previous
        previous = pivot[i]

    solution = [0] * _WIDTH
    for i in range(_WIDTH - 1, 0, -1):
        rhs = a[i][-1] - sum(a[i][j] * solution[j] for j in range(i + 1, _WIDTH))
        solution[i] = Fraction(rhs, a[i][i])
    return tuple(round(x * M) for x in solution[1:])


def fit(examples):
    """Consume each calibration question once. Its candidates share unit weight."""
    groups = {}
    questions = 0
    for table, hidden in examples:
        n = len(table.items)
        need(n == len(table.raw), "candidate count")
        if not n:
            continue
        need(n <= _INT64 // (MAX * MAX), "question too large")
        # Multiply the intercept, predictors and response by the same scale.
        block = np.empty((n, _WIDTH + 1), dtype=np.int64)
        block[:, 0] = MAX
        block[:, 1:-1] = table.normalized()
        block[:, -1] = np.fromiter((item in hidden for item in table.items), np.int64, n) * MAX
        gram = block[:, :-1].T @ block
        if n not in groups:
            groups[n] = np.zeros(gram.shape, dtype=object)
        groups[n] += gram.astype(object)  # Python integers across questions.
        questions += 1

    if not questions:
        return ((0,) * len(FIELDS),) * len(_PENALTIES)
    # Clear the 1/n candidate weights before solving, without a float conversion.
    common = lcm(*groups)
    system = sum(matrix * (common // n) for n, matrix in groups.items()).tolist()
    return tuple(_slopes(system, rate * questions * common) for rate in _PENALTIES)


def raw_scores(table, slopes):
    """Return twelve raw columns followed by the three fitted ranking scores."""
    need(len(slopes) == len(_PENALTIES) and all(
        len(row) == len(FIELDS) and all(type(x) is int for x in row)
        and sum(map(abs, row)) <= _INT64 // MAX for row in slopes
    ), "invalid or oversized slopes")
    z = table.normalized().astype(np.int64)
    fitted = np.asarray(slopes, dtype=np.int64) @ z.T
    return (*table.raw.T, *fitted)


def select(totals):
    """Resolve a tie by retaining the first listed comparator."""
    need(len(totals) == len(FIELDS) + len(_PENALTIES) and all(
        isinstance(x, (int, np.integer)) and not isinstance(x, bool) and x >= 0 for x in totals
    ), "expected fifteen hit counts")
    return max(range(len(totals)), key=totals.__getitem__)
