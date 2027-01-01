"""Necessary conditions for two improvements to meet a common point margin."""
from collections import Counter
from fractions import Fraction
from itertools import combinations

from editions import need

MARGIN = Fraction(1, 500)


def best_weight(left, right):
    """Locate the leftmost minimizer of a sum of upper envelopes on [0,1]."""
    changes = Counter()
    slope = 0
    for (a, b), (c, d) in zip(left, right, strict=True):
        # The alternatives start at c and d with slopes a-c and b-d.
        u, v = a - c, b - d
        slope += max(u, v) if c == d else u if c > d else v
        if (c - d) * (a - b) < 0:
            knot = Fraction(c - d, v - u)
            need(0 < knot < 1)
            changes[knot] += abs(v - u)
    if slope >= 0:
        return Fraction(0)
    for knot in sorted(changes):
        slope += changes[knot]
        if slope >= 0:
            return knot
    return Fraction(1)


def certificate(first, second, denominator):
    """Check optimality by evaluating all active lines at the proposed weight."""
    need(denominator > 0 and len(first) == len(second) > 0)
    weight = best_weight(first, second)
    a, b = weight.numerator, weight.denominator
    total, before, after = 0, 0, 0
    for v, w in zip(first, second, strict=True):
        amounts = [a*x + (b-a)*y for x, y in zip(v, w, strict=True)]
        need(len(amounts) == 2)
        top = max(amounts)
        total += top
        slopes = [v[i] - w[i] for i in range(2) if amounts[i] == top]
        before += min(slopes)
        after += max(slopes)
    need((a == 0 or before < 0) and (a == b or after >= 0), "invalid minimizing weight")
    return Fraction(total, b*denominator), weight


def ratio(value):
    return [value.numerator, value.denominator]


def compare(names, vectors, denominator, sign=1):
    need(sign in (-1, 1) and len(set(names)) == len(names) >= 2)
    signed = {key:[(sign*a, sign*b) for a, b in vectors[key]] for key in names}
    trials = []
    for left, right in combinations(sorted(names), 2):
        bound, mix = certificate(signed[left], signed[right], denominator)
        trials.append((bound, left, right, mix))
    best, first, second, weight = min(trials)
    return dict(pairs=len(trials), impossible=sum(t[0] < MARGIN for t in trials),
                first=first, second=second, first_weight=ratio(weight), sign=sign, upper=ratio(best))


def families(targets, vectors, denominator):
    groups = {family:[t.name for t in targets if t.family == family and t.test == "margin"]
              for family in ("learning", "decisions", "procedure", "credit")}
    need(list(map(len, groups.values())) == [6, 4, 16, 2])
    groups["joint"] = groups["learning"] + groups["decisions"] + groups["procedure"]
    results = {k:compare(names, vectors, denominator) for k, names in groups.items()}
    order = ("order.J.G4", "order.J.G5")
    for label, sign in (("original", 1), ("reversed", -1)):
        results[label] = compare(order, vectors, denominator, sign)
    return results
