"""Decimal reference calculations for fits, sequential forecasts and comparison menus."""
from collections import defaultdict
from decimal import Decimal as D, ROUND_HALF_UP, localcontext
from fractions import Fraction

from availability import need
from verify_journals import _parts


def attributes(row, clean, received):
    title = clean(row["title"].strip())
    byline = row["authorString"].strip()
    words = _parts(title)
    n = len(words)
    by = [x for x in byline.split(",") if _parts(x)]
    contains = len([w for w in words if any(v.isdigit() for v in w)])
    raw = [D(n)/14-1, D(len(by))/8-1, (D(len("".join(words)))/n-6)/4, D(4*contains)/n,
           D(int(bool(set(title) & set("?:")))), D(int(max(map(ord, title)) > 127)),
           D(row["firstPublicationDate"][:4])-2024, D(int(max(map(ord, byline)) > 127))]
    encoded = [int((max(-1, min(x, 1))*D(1000)).quantize(D(1), rounding=ROUND_HALF_UP)) for x in raw]
    need(tuple(encoded) == received.values)
    need(received.band == (0 if len(by) == 1 else 1 if len(by) <= 4 else 2 if len(by) <= 8 else 3))


def _substitute(matrix, rhs):
    """Cholesky decomposition with forward and backward substitution."""
    n = len(rhs)
    lower = [[D(0)]*n for _ in range(n)]
    step = [D(0)]*n
    for i in range(n):
        for j in range(i+1):
            value = matrix[i][j] - sum(lower[i][k]*lower[j][k] for k in range(j))
            lower[i][j] = value.sqrt() if i == j else value/lower[j][j]
        step[i] = (rhs[i]-sum(lower[i][k]*step[k] for k in range(i))) / lower[i][i]
    result = [D(0)]*n
    for i in reversed(range(n)):
        result[i] = (step[i]-sum(lower[k][i]*result[k] for k in range(i+1, n))) / lower[i][i]
    return result


def _fit(rows, width, stored):
    patterns = defaultdict(list)
    for features, y in rows:
        patterns[tuple(features.values[:width])].append(y)
    size = width+1
    beta = [D(0)]*size
    design = [((D(1), *(D(k)/1000 for k in key)), len(v), sum(v)) for key, v in patterns.items()]
    for _ in range(55):
        info = [[D(4*int(i == j and i > 0)) for i in range(size)] for j in range(size)]
        gradient = [D(0)] + [4*b for b in beta[1:]]
        for x, n, positives in design:
            log_odds = sum(a*b for a, b in zip(x, beta, strict=True))
            rate = 1/(1+(-log_odds).exp())
            err, w = n*rate-positives, n*rate*(1-rate)
            for i, a in enumerate(x):
                gradient[i] += a*err
                for j in range(i+1):
                    info[i][j] += w*a*x[j]
        if max(map(abs, gradient)) < D("1e-17"):
            need(all(abs(v*10**9-b) < D("0.51") for v, b in zip(beta, stored, strict=True)),
                 "different penalized logistic fit")
            return
        update = _substitute(info, gradient)
        norm = max(D(1), max(map(abs, update)))
        beta = [v-u/norm for v, u in zip(beta, update, strict=True)]
    raise ValueError("independent regression check failed")


def _prob(v):
    value = D(v.numerator)/v.denominator if type(v) is Fraction else v
    return int((max(D("0.01"), min(D("0.99"), value))*1000).quantize(D(1), rounding=ROUND_HALF_UP))


def verify_fit(panels, ref):
    rows = [(x, y) for points, labels in panels for x, y in zip(points, labels, strict=True)]
    need(len(rows) == ref.count and sum(y for x, y in rows) == ref.hits)
    with localcontext() as ctx:
        ctx.prec = 34
        _fit(rows, 2, ref.basic)
        _fit(rows, 8, ref.rich)
    for idx in range(4):
        sample = [y for x, y in rows if x.band == idx]
        need((sum(sample), len(sample)) == ref.bands[idx])
    discord = sum(int(v != w) for _, levels in panels for v in levels for w in levels)
    count, yes = len(rows), sum(y for _, y in rows)
    rho = 1-Fraction(discord*count, 14*yes*(count-yes))
    strength = max(Fraction(1, 4), min(Fraction(64), 1/rho-1)) if rho > 0 else Fraction(64)
    need(ref.prior == strength)
    need(ref.mean == Fraction(yes+1, count+2))


def verify_series(reference, points, known, values, forecasts):
    """Check quantization against Decimal exponentials and exact count adjustments."""
    for i, (point, received) in enumerate(zip(points, values, strict=True)):
        need(point.values == received.features)
        numbers = []
        for coef in (reference.basic, reference.rich):
            v = D(coef[0]) + sum(D(x)*b/1000 for x, b in zip(point.values[:len(coef)-1], coef[1:], strict=True))
            numbers.append(_prob(1/(1+(-v/10**9).exp())))
        successes, count = reference.bands[point.band]
        mean = Fraction(reference.hits+1, reference.count+2)
        numbers.append(_prob(Fraction(successes*(reference.count+2)+16*(reference.hits+1),
                                     (reference.count+2)*(count+16))))
        need((received.base, received.rich, received.grouped, received.pooled) == (*numbers, _prob(mean)))
        for weight in (2, reference.prior):
            outcomes = known[:i]
            numbers.append(_prob(mean+(sum(outcomes)-len(outcomes)*mean)/(weight+len(outcomes))))
        need(numbers == [v[i] for v in forecasts])


def verify_path(known, series, rotation, trials):
    stack = [0]
    offers = [1, 2, 3, 4]
    sequence = offers[rotation:] + offers[:rotation]
    need(len(trials) == len(known) == 4)
    for i, (keys, menu, action) in enumerate(trials):
        back = stack[-2] if len(stack) > 1 else None
        expected = stack[-1], sequence[i], back
        need(keys == expected and menu.observed == known[:i+1])
        costs = []
        for j, code in enumerate(expected):
            t = menu.tracks[j]
            if code is None:
                need(t is None)
                continue
            pred = series[code]
            need(t.past == pred[:i+1])
            need(t.new == (pred[i+1:] if i == 3 else (pred[i+1],)))
            costs.append(sum((pred[v]-1000*known[v])**2 for v in range(i+1)))
        need(costs.index(min(costs)) == action)
        if action == 1:
            stack.append(sequence[i])
        elif action == 2:
            stack.pop()
