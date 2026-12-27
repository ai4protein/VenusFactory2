"""Six frozen probability benchmarks for the narrow-library diagnostic."""
from bisect import bisect_left
from dataclasses import dataclass
from math import exp, fsum, isfinite, log1p, sqrt, ulp


METHODS = ("rate", "exact", "literal", "cosine", "isotonic", "ridge")
GRADIENT_TOL = 1e-10


@dataclass(frozen=True)
class State:
    rate: float
    knots: tuple[float, ...]
    levels: tuple[float, ...]
    coefficients: tuple[float, ...]  # Penalized intercept, then ten raw features.
    gradient_inf: float


def _features(row):
    values = row["features"]
    if (type(values) not in (list, tuple) or len(values) != 10
            or any(type(v) not in (int, float) or not 0 <= v <= 1 for v in values)):
        raise ValueError("Expected ten finite features in [0,1]")
    return tuple(map(float, values))


def _nonempty(row):
    flag = row["nonempty"]
    if type(flag) is not bool:
        raise ValueError("Expected a Boolean recommendation indicator")
    return flag


def _isotonic(counts):
    """Pool tied scores first. Compare block means using exact integer counts."""
    knots = tuple(sorted(counts))
    blocks = []
    for score in knots:
        positive, weight = counts[score]
        width = 1
        while blocks and blocks[-1][0]*weight > positive*blocks[-1][1]:
            p, n, w = blocks.pop()
            positive, weight, width = positive+p, weight+n, width+w
        blocks.append((positive, weight, width))
    # Preserve both ends of every pooled interval in the interpolant.
    levels = tuple(p/n for p, n, width in blocks for _ in range(width))
    return knots, levels


def _interpolate(state, score):
    x, y = state.knots, state.levels
    i = bisect_left(x, score)
    if i == len(x):
        return y[-1]
    if i == 0 or x[i] == score:
        return y[i]
    fraction = (score-x[i-1])/(x[i]-x[i-1])
    return y[i-1]+fraction*(y[i]-y[i-1])


def _sigmoid(score):
    t = exp(-abs(score))
    return 1/(1+t) if score >= 0 else t/(1+t)


def _dot(x, y):
    return fsum(a*b for a, b in zip(x, y, strict=True))


def _solve(lower, rhs):
    """Cholesky solve using only the lower triangle of the positive Hessian."""
    n = len(rhs)
    factor = []
    z = []
    for i in range(n):
        row = []
        for j in range(i):
            inner = fsum(row[k]*factor[j][k] for k in range(j))
            row.append((lower[i][j]-inner)/factor[j][j])
        diagonal = sqrt(lower[i][i]-_dot(row, row))
        z.append((rhs[i]-_dot(row, z))/diagonal)
        factor.append([*row, diagonal])
    result = [0.0]*n
    for i in reversed(range(n)):
        tail = fsum(factor[j][i]*result[j] for j in range(i+1, n))
        result[i] = (z[i]-tail)/factor[i][i]
    return tuple(result)


def _objective(beta, margins):
    # A signed row is (2*y-1) times the augmented feature vector.
    return _dot(beta, beta)/2 + fsum(max(0, -s)+log1p(exp(-abs(s))) for s in margins)


def _ridge(signed):
    """Damped Newton updates for summed log loss plus ||beta||^2/2."""
    columns = tuple(zip(*signed, strict=True))
    beta = (0.0,)*len(columns)
    margins = [0.0]*len(signed)
    for _ in range(80):
        errors = [_sigmoid(-s) for s in margins]
        gradient = tuple(b-_dot(col, errors) for b, col in zip(beta, columns, strict=True))
        norm = max(map(abs, gradient))
        if not isfinite(norm):
            raise ArithmeticError("Nonfinite ridge gradient")
        if norm <= GRADIENT_TOL:
            return beta, norm
        weights = [t/(1+t)**2 for t in (exp(-abs(s)) for s in margins)]
        lower = []
        for i, col in enumerate(columns):
            weighted = [w*x for w, x in zip(weights, col, strict=True)]
            lower.append([_dot(weighted, columns[j])+(i == j) for j in range(i+1)])
        direction = _solve(lower, gradient)
        decrease = _dot(gradient, direction)
        current = _objective(beta, margins)
        # Close to convergence the objective change can round to zero.
        # Acceptance still requires the gradient tolerance before returning.
        step = 1.0
        for _ in range(50):
            trial = tuple(b-step*d for b, d in zip(beta, direction, strict=True))
            updated = [_dot(trial, row) for row in signed]
            if _objective(trial, updated) <= current-1e-4*step*decrease+4*ulp(current):
                beta, margins = trial, updated
                break
            step /= 2
        else:
            raise ArithmeticError("Ridge line search failed")
    raise ArithmeticError("Ridge gradient did not converge")


def fit(rows):
    """Fit only delivered recommendations in the caller's training partition."""
    counts, signed = {}, []
    for row in rows:
        if not _nonempty(row):
            continue
        features = _features(row)
        correct = row["correct"]
        if type(correct) is not bool:
            raise ValueError("Expected a Boolean training label")
        bucket = counts.setdefault(features[2], [0, 0])
        bucket[0] += correct
        bucket[1] += 1
        x = (1.0, *features)
        signed.append(x if correct else tuple(-v for v in x))
    if not signed:
        raise ValueError("No nonempty training recommendations")
    rate = sum(pos for pos, _ in counts.values())/len(signed)
    knots, levels = _isotonic(counts)
    coefficients, norm = _ridge(signed)
    return State(rate, knots, levels, coefficients, norm)


def predict(state, row):
    """Read only the proposal indicator and its ten observable features."""
    if not _nonempty(row):
        return dict.fromkeys(METHODS, 0.0)
    x = _features(row)
    return dict(rate=state.rate, exact=x[1], literal=x[0], cosine=x[2],
                isotonic=_interpolate(state, x[2]),
                ridge=_sigmoid(_dot(state.coefficients, (1.0, *x))))
