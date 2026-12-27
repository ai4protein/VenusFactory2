"""Exact Brier scores from window totals, without retaining row predictions."""
from fractions import Fraction
from itertools import combinations, product


METHODS = ("q", "journal", "weekday", "recent", "combined", "selector", "eb")
SCALE = 1_000_000
DIVISOR = SCALE**2 // 10_000
PAIRS = tuple(combinations(range(5), 2))


def aggregate(batch):
    """Sum seven squared residuals and ten squared prediction differences."""
    if type(batch) is not tuple or not batch:
        raise ValueError("Expected a nonempty window")
    errors = [0]*7
    distances = [0]*len(PAIRS)
    for record in batch:
        if type(record) is not tuple or len(record) != 2:
            raise ValueError("Expected a prediction and target pair")
        p, y = record
        if type(y) is not int or y not in (0, 1):
            raise ValueError("Expected an integer binary target")
        if (type(p) is not tuple or len(p) != 7 or
                not all(type(v) is int and 0 <= v <= SCALE for v in p)):
            raise ValueError("Expected seven probabilities in integer millionths")
        for j, v in enumerate(p):
            errors[j] += (v-SCALE*y)**2
        for k, (i, j) in enumerate(PAIRS):
            distances[k] += (p[i]-p[j])**2
    return {"n": len(batch), "errors": errors, "distances": distances}


def _check(stats):
    if type(stats) is not dict or set(stats) != {"n", "errors", "distances"}:
        raise ValueError("Invalid window statistics")
    n = stats["n"]
    if type(n) is not int or n <= 0:
        raise ValueError("Invalid window size")
    for values, size in ((stats["errors"], 7), (stats["distances"], len(PAIRS))):
        if (type(values) is not list or len(values) != size or
                not all(type(v) is int and 0 <= v <= n*SCALE**2 for v in values)):
            raise ValueError("Invalid sum of squares")
    # For a common binary label the two residuals always have like signs.
    e = stats["errors"]
    for (i, j), distance in zip(PAIRS, stats["distances"], strict=True):
        twice_dot = e[i]+e[j]-distance
        if twice_dot < 0 or twice_dot % 2 or twice_dot**2 > 4*e[i]*e[j]:
            raise ValueError("Inconsistent prediction distances")


def _mixture(stats, mask):
    # For weights w summing to one, the mixture loss equals the weighted
    # individual losses minus sum_{i<j} w_i w_j (p_i-p_j)^2. Keep weights in
    # quarters, so no extra rounding occurs even at one millionth resolution.
    counts = (4-mask.bit_count(), *((mask >> i) & 1 for i in range(4)))
    weighted = sum(k*stats["errors"][i] for i, k in enumerate(counts))
    spread = sum(counts[i]*counts[j]*d
                 for (i, j), d in zip(PAIRS, stats["distances"], strict=True))
    return Fraction(4*weighted-spread, 16*stats["n"]*DIVISOR)


def loss(stats, mask):
    """Mean loss in Brier basis points with each unselected quarter assigned to q."""
    if type(mask) is not int or not 0 <= mask <= 15:
        raise ValueError("Expected a four-bit integer mask")
    _check(stats)
    return _mixture(stats, mask)


def controls(stats):
    """Full-weight comparator losses followed by the all-candidate mixture."""
    _check(stats)
    denominator = stats["n"]*DIVISOR
    result = {name: Fraction(value, denominator)
              for name, value in zip(METHODS, stats["errors"], strict=True)}
    result["mixture"] = _mixture(stats, 15)
    return result


def offers(stats):
    """Full-weight candidate improvements over q for the four gate signals."""
    _check(stats)
    e = stats["errors"]
    return tuple(Fraction(e[0]-v, stats["n"]*DIVISOR) for v in e[1:5])


def ceiling(b, c):
    """Best mean gain over two windows under all 3**4 legal decisions."""
    _check(b)
    _check(c)
    trial = [_mixture(b, mask) for mask in range(16)]
    audit = [_mixture(c, mask) for mask in range(16)]
    best = trial[0]+audit[0]
    for actions in product(range(3), repeat=4):
        # 0 declines, 1 trials then withdraws, 2 trials and retains.
        entered = sum(1 << i for i, a in enumerate(actions) if a)
        kept = sum(1 << i for i, a in enumerate(actions) if a == 2)
        best = min(best, trial[entered]+audit[kept])
    return (trial[0]+audit[0]-best)/2
