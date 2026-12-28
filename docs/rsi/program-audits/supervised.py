"""Leave-one-journal-out approval using two paired ridge regressions.

Each journal contributes its mean squared error for each switch. The
intercept penalty is 0.01, all other coefficients have unit penalty.
Actions are 0 (keep), 1 (install), 2 (restore), in priority order.
"""

from math import fsum, isfinite


_SHARED = 8  # Constant followed by the seven supplied features.
_MENUS = 27
_TOL = 1e-10


def _empty():
    # Columns are the shared predictors followed by the two gain targets.
    return [[0.0] * (_SHARED + 2) for _ in range(_SHARED + _MENUS)]


def _moments(journal):
    if type(journal) not in (list, tuple) or not journal:
        raise ValueError("Expected a nonempty journal")
    result = _empty()
    weight = 1.0 / len(journal)
    for row in journal:
        if type(row) is not dict:
            raise ValueError("Expected a row dictionary")
        m, v, features = (row.get(k) for k in ("m", "v", "features"))
        if type(m) is not int or not 0 <= m < _MENUS:
            raise ValueError("Invalid menu")
        if (type(v) not in (list, tuple) or len(v) != 3 or
                any(type(x) is not int or not 0 <= x <= 2 for x in v)):
            raise ValueError("Invalid returns")
        if (type(features) not in (list, tuple) or len(features) != 7 or
                any(type(x) not in (int, float) or not -1 <= x <= 1 or
                    not isfinite(x) for x in features)):
            raise ValueError("Invalid decision features")
        x = (1.0, *features)
        values = (*x, v[1] - v[0], v[2] - v[0])
        for i, value in enumerate(x):
            if value:
                scale = weight * value
                target = result[i]
                for k, z in enumerate(values):
                    target[k] += scale * z
        menu = result[_SHARED + m]
        for k, z in enumerate(values):
            menu[k] += weight * z
    return result


def _add(left, right):
    return [[a + b for a, b in zip(x, y)] for x, y in zip(left, right)]


def _solve(matrix):
    """Solve a positive definite system with two right-hand sides in place."""
    for i, pivot in enumerate(matrix):
        for j in range(i + 1, _SHARED):
            row = matrix[j]
            scale = row[i] / pivot[i]
            for k in range(i + 1, _SHARED + 2):
                row[k] -= scale * pivot[k]
    for i in reversed(range(_SHARED)):
        row = matrix[i]
        for k in (-2, -1):
            row[k] = (row[k] - fsum(row[j] * matrix[j][k]
                                    for j in range(i + 1, _SHARED))) / row[i]
    return [[row[k] for row in matrix] for k in (-2, -1)]


def _dot(x, beta):
    return fsum(a * b for a, b in zip(x, beta))


def _fit(stats):
    # For menu m, its fitted offset is (sum_m(y) - sum_m(x) beta)
    # divided by (1 + mass_m). Eliminate the diagonal one-hot block
    # analytically, leaving only eight shared coefficients per target.
    matrix, menus = stats[:_SHARED], stats[_SHARED:]
    for i, row in enumerate(matrix):
        row[i] += 0.01 if i == 0 else 1.0
    base = [matrix[0][k] / matrix[0][0] for k in (-2, -1)]
    for menu in menus:
        for i, row in enumerate(matrix):
            if menu[i]:
                scale = menu[i] / (1.0 + menu[0])
                for k, value in enumerate(menu):
                    row[k] -= scale * value
    # The first row alone solves the menu-only model after elimination.
    reduced = [matrix[0][k] / matrix[0][0] for k in (-2, -1)]
    beta = _solve(matrix)
    return base, reduced, beta, menus


def _action(gains):
    scores = (0.0, *gains)
    best = max(scores)
    return next(i for i, score in enumerate(scores) if best - score <= _TOL)


def fit_predict(panel):
    """Return journal-aligned lists of predictions, preserving row order.

    Prefix and suffix sums exclude the held journal even from intermediate
    training sums. A sole journal has no training evidence and predicts keep.
    """
    if type(panel) not in (list, tuple) or not panel:
        raise ValueError("Expected a nonempty journal panel")
    blocks = [_moments(journal) for journal in panel]
    future = [_empty()]
    for block in reversed(blocks[1:]):
        future.append(_add(block, future[-1]))
    past = _empty()
    out = {"intercept": [], "menu": [], "full": []}
    for journal, block in zip(panel, blocks):
        base, reduced, beta, menus = _fit(_add(past, future.pop()))
        out["intercept"].append([_action(base)] * len(journal))
        simple, full = [], []
        for row in journal:
            menu = menus[row["m"]]
            denom = 1.0 + menu[0]
            x = (1.0, *row["features"])
            simple.append(_action((b + menu[k]) / denom
                                  for b, k in zip(reduced, (-2, -1))))
            full.append(_action(_dot(x, b) + (menu[k] - _dot(menu, b)) / denom
                                for b, k in zip(beta, (-2, -1))))
        out["menu"].append(simple)
        out["full"].append(full)
        past = _add(past, block)
    return out
