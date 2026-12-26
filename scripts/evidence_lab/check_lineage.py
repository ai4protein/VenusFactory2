"""Standalone numerical replay for a sequence of literature ranking decisions."""
from __future__ import annotations

from fractions import Fraction


def _vector(values, n, bounds=None):
    if (type(values) not in (tuple, list) or len(values) != n
            or any(type(x) is not int for x in values)):
        raise ValueError(f"Expected {n} integers")
    if bounds is not None and not all(bounds[0] <= x <= bounds[1] for x in values):
        raise ValueError("Integer outside the permitted range")
    return values


def _mean(total, n):
    """Nearest integer, resolving negative and positive half ties toward even."""
    q, r = divmod(total, n)
    return q + int(2*r > n or (2*r == n and q % 2))


def _dot(left, right):
    return sum(a*b for a, b in zip(left, right, strict=True))


def _average(rows):
    if not rows:
        return [0]*16
    return [_mean(sum(column), len(rows)) for column in zip(*rows, strict=True)]


def _memory(records):
    """Each record is either an error with its signed consequence, or None."""
    denominator = len(records)+2
    errors = [r for r in records if r is not None]
    if not errors:
        return [0]*16, 0
    shift = [_mean(sum(r[0][i] for r in errors), denominator) for i in range(16)]
    correction = _mean(sum(r[1] for r in errors), denominator)
    return shift, correction


def replay(rule, prior, group):
    """Return 18 chronological [incumbent, proposal, x, y, z, action, credit] rows.

    The two weight vectors sum to 100. Projections and credit are integer
    hundredths of a basis point, without division by the weight sum.
    """
    if type(rule) is not dict:
        raise ValueError("Expected rule parameters")
    generate = _vector(rule.get("generate"), 8, (-100, 100))
    trial = _vector(rule.get("trial"), 8, (-100, 100))
    review = _vector(rule.get("review"), 9, (-100, 100))
    mass = _vector(rule.get("mass"), 4, (0, 100))
    if sum(mass) != 100 or list(mass) != sorted(mass, reverse=True):
        raise ValueError("Expected a nonincreasing allocation summing to 100")
    _vector(prior, 16, (0, 10000))
    if type(group) not in (tuple, list) or len(group) != 6:
        raise ValueError("Expected six queries")
    incumbent = [0]*16
    incumbent[prior.index(max(prior))] = 100
    completed = []
    records = {k: [] for k in "RAW"}
    result = []
    for pools in group:
        if type(pools) not in (tuple, list) or len(pools) != 9:
            raise ValueError("Expected nine pools per query")
        local = []
        for start in (0, 3, 6):
            X, Y, Z = (_vector(row, 16, (0, 10000)) for row in pools[start:start+3])
            history = [prior, _average(completed), _average(local)]
            previous = local[-1] if local else [0]*16
            shifts, corrections = zip(*(_memory(records[k]) for k in "RAW"), strict=True)
            features = [*history, previous, X, *shifts]
            scores = [_dot(generate, column) for column in zip(*features, strict=True)]
            order = sorted(range(16), key=lambda i: (-scores[i], -prior[i], i))
            offer = [0]*16
            for i, weight in zip(order[:4], mass, strict=True):
                offer[i] = weight

            def difference(values):
                return _dot(offer, values) - _dot(incumbent, values)

            # The first test sees X only. A trial allows the second test to see Y.
            context = list(map(difference, history))
            x = difference(X)
            admitted = _dot(trial, [*context, x, *corrections, 10000]) > 0
            y = difference(Y)
            accepted = admitted and _dot(review, [*context, x, y, *corrections, 10000]) > 0
            action = "A" if accepted else "W" if admitted else "R"
            z = difference(Z)
            credit = _dot(offer if admitted else incumbent, Y)
            credit += _dot(offer if accepted else incumbent, Z)
            result.append([incumbent[:], offer[:], x, y, z, action, credit])
            mistake = z < 0 if accepted else z > 0
            error = ([last-first for first, last in zip(X, Z, strict=True)], z) if mistake else None
            records[action].append(error)
            if accepted:
                incumbent = offer
            completed.extend((X, Y, Z))
            local.extend((X, Y, Z))
    return result


def gate(spec, A, B):
    """Return the outer action using exact means and mean absolute deviations."""
    u, w, v = _vector(spec, 3, (-100, 100))
    if w < 0:
        raise ValueError("The first batch weight must be nonnegative")

    n = len(A)
    if n not in (2, 16):
        raise ValueError("Expected a pair or 16 groups")

    def moments(values):
        _vector(values, n)
        center = Fraction(sum(values), n)
        return center, sum(abs(x-center) for x in values)/n

    a, spread_a = moments(A)
    b, spread_b = moments(B)
    if 100*a <= u*spread_a:
        return "R"
    mean = w*a + (100-w)*b
    deviation = w*spread_a + (100-w)*spread_b
    return "A" if 100*mean > v*deviation else "W"
