"""Read back both supervised controls without the primary solver or scalar features."""
from decimal import Decimal, localcontext
from itertools import combinations, combinations_with_replacement, permutations
from fractions import Fraction

from literature_http import need, pack
import read_positions
import independent_reader as alt

KEYS = "abcdefghijkl"
MONOMIALS = list(KEYS) + ["".join(z) for z in combinations_with_replacement(KEYS, 2)]


def fitting(vectors, labels):
    docs = []
    for k in range(15):
        for side in ("support", "target"):
            rows = vectors[str(k)][side]
            bits = labels[str(k)][side]
            need(len(rows) == len(bits) == 80 and all(type(x) is int and x in (0, 1) for x in bits))
            need(all(len(r) == 12 and all(type(x) is int and 0 <= x <= 1000 for x in r) for r in rows))
            docs.append((rows, int("".join(map(str, bits[::-1])), 2)))
    return docs


def normal_equations(fitted):
    x, y = [], []
    for vectors, mask in fitted:
        for j, row in enumerate(vectors):
            x.append([1000000] + [k * 1000 for k in row] + [a * b for a, b in combinations_with_replacement(row, 2)])
            y.append(1000000 * ((mask >> j) & 1))
    need(len(x) == 2400)
    columns = list(zip(*x, strict=True))
    equations = []
    for i, left in enumerate(columns):
        cross = [sum(a * b for a, b in zip(left, right, strict=True)) for right in [*columns, y]]
        if i:
            cross[i] += 10**12
        equations.append(cross)
    return equations


def recover(equations, n):
    """Eliminate the intercept first, then solve the centered ridge system.

    Verify the nearest integer without assuming that the decimal solve is
    exact. For slopes the centered normal matrix dominates (10^12) I.
    An exact residual bound also bounds the intercept through the means.
    """
    with localcontext() as ctx:
        ctx.prec = 84
        a = [[Decimal(k) for k in row[:n] + [row[-1]]] for row in equations[:n]]
        for j in range(n):
            row = a[j]
            need(row[j] > 0)
            denom = row[j]
            for k in range(j, n + 1):
                row[k] /= denom
            for i in range(n):
                if i != j:
                    r = a[i]
                    factor = r[j]
                    for k in range(j, n + 1):
                        r[k] -= factor * row[k]
        x = [Fraction(r[-1]) for r in a]
    res = [abs(sum(row[k] * x[k] for k in range(n)) - row[-1]) for row in equations[:n]]
    # Each column mean is at most one. Each centered residual is at most
    # twice max(res). Apply the Euclidean bound twice for the intercept.
    bound = (2 * n + 1) * max(res) / 10**12
    rounded = [round(v * 10**6) for v in x]
    for value, q in zip(x, rounded, strict=True):
        gap = abs(value * 10**6 - q) + bound * 10**6
        need(gap < Fraction(1, 2) or (not bound and gap == Fraction(1, 2)), "coefficient rounding undecidable")
    return rounded


def reduced(coefficients):
    maximum = max(map(abs, coefficients[1:]))
    if not maximum:
        return None
    order = sorted(zip(MONOMIALS[:len(coefficients)-1], coefficients[1:], strict=True),
                   key=lambda row: -abs(row[1]))
    nonzero = []
    for key, w in order[:16]:
        val, rem = divmod(999 * abs(w), maximum)
        val += int(2 * rem > maximum or (2 * rem == maximum and val % 2 != 0))
        if val:
            nonzero.append((key, val if w > 0 else -val))
    return " ".join(str(k) + v for v, k in sorted(nonzero))


def training_summary(fitted, control):
    counts, means = [], []
    for mark in (0, 1):
        rows = [v for doc, bits in fitted for j, v in enumerate(doc) if ((bits >> j) & 1) == mark]
        counts.append(len(rows))
        means.append([alt.scale(sum(column), len(rows) * 1000) for column in zip(*rows)] if rows else None)
    refs = [alt.fitting_precision(alt.BASE["rank"], fitted)]
    selections = [alt.supervised(doc, *control) for doc, mask in fitted]
    refs.extend(alt.scale(sum((v[i] & mask).bit_count() for v, (_, mask) in zip(selections, fitted)), 480)
                for i in range(2))
    singles = [[alt.fitting_precision(sign + c, fitted) for c in KEYS] for sign in ("1", "-1")]
    return dict(counts=counts, mean=means, single=singles, reference=refs)


def audit(vectors, labels, report):
    fitted = fitting(vectors, labels)
    normal = normal_equations(fitted)
    fits = [recover(normal, k) for k in (13, 91)]
    formulas = ["1i", "2a -1l", "1a 3i -1l", *map(reduced, fits)]
    issues = []
    if None in formulas:
        issues.append("zero_fit")
    if len(set(formulas)) != 5:
        issues.append("expression_collision")
    distances = []
    if None not in formulas:
        choices = [[alt.top(alt.ordered(expr, v), 16) for v, _ in fitted] for expr in formulas]
        for i, j in combinations(range(5), 2):
            distances.append([i, j, sum(x != y for x, y in zip(choices[i], choices[j]))])
        if min(v[2] for v in distances) == 0:
            issues.append("shortlist_collision")
    orders = sorted(permutations(range(5)), key=lambda v: read_positions.order("proposal_order", v))[:12]
    table = dict(formulas=formulas, weights=fits, fixed=training_summary(fitted, fits),
                 differences=distances, orders=orders, failures=issues)
    need(pack(table) == pack(report), "training inputs disagree")
    return fitted
