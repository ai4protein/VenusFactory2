"""Independent verification of a narrow-library report from supplied rows.

The caller passes the fitted 2019 state so rounding-sensitive predictions can
be reproduced byte for byte. No retrieval, model fitting, files or requests.
This audit starts with the supplied features, not the catalogue behind them.
"""

from bisect import bisect_right
from collections import Counter
from hashlib import sha256
import json
from math import exp, fsum, isclose, isfinite, ulp


METHODS = ("rate", "exact", "literal", "cosine", "isotonic", "ridge")
YEARS = (2019, 2020, 2021)


def _check(test, name):
    if not test:
        raise ValueError("Library audit: " + name)


def _encode(obj):
    return (json.dumps(obj, allow_nan=False, separators=(",", ":"), sort_keys=True) + "\n").encode()


def _numeric(v):
    return type(v) in (int, float) and isfinite(v)


def _equal(actual, expected, path):
    if type(expected) is dict:
        _check(type(actual) is dict and actual.keys() == expected.keys(), path + " fields")
        for k, value in expected.items():
            _equal(actual[k], value, path + "." + k)
    elif type(expected) is float:
        _check(_numeric(actual) and isclose(actual, expected, rel_tol=1e-13, abs_tol=5e-15), path)
    else:
        _check(type(actual) is type(expected) and actual == expected, path)


def _split(rows):
    years = {y: [] for y in YEARS}
    seen = set()
    for row in rows:
        q, year, features = row["q"], row["year"], row["features"]
        _check(type(q) is str and q and q not in seen, "query keys")
        seen.add(q)
        _check(type(year) is int and year in years, "year")
        _check(type(row["journal"]) is str and row["journal"], "journal key")
        _check(all(type(row[k]) is bool for k in ("literal", "nonempty", "available", "correct")),
               "indicator types")
        _check(not row["correct"] or row["available"] and row["nonempty"], "impossible match")
        if row["nonempty"]:
            _check(type(features) in (tuple, list) and len(features) == 10 and
                   all(_numeric(x) and 0 <= x <= 1 for x in features) and
                   features[0] == int(row["literal"]) and features[1] in (0, 1), "features")
        else:
            _check(features is None, "features without a proposal")
        years[year].append(row)
    _check(all(years.values()), "empty split")
    return years


def _calibration(train):
    """Slopes of the lower convex hull of cumulative counts at tied cosines."""
    counts, hits = Counter(), Counter()
    for row in train:
        x = float(row["features"][2])
        counts[x] += 1
        hits[x] += int(row["correct"])
    knots = sorted(counts)
    hull = [(0, 0, 0)]
    for i, score in enumerate(knots, 1):
        a, b, _ = hull[-1]
        x, y = a + counts[score], b + hits[score]
        while len(hull) > 1:
            p, q, _ = hull[-2]
            u, v, _ = hull[-1]
            if (v-q)*(x-u) < (y-v)*(u-p):
                break
            hull.pop()
        hull.append((x, y, i))
    levels = []
    for (p, q, i), (x, y, j) in zip(hull, hull[1:]):
        levels.extend([(y-q)/(x-p)] * (j-i))
    return tuple(knots), tuple(levels)


def _interpolate(knots, levels, x):
    right = bisect_right(knots, x)
    if not right:
        return levels[0]
    left = right - 1
    if right == len(knots) or x == knots[left]:
        return levels[left]
    alpha = (x - knots[left]) / (knots[right] - knots[left])
    return levels[left] + alpha * (levels[right] - levels[left])


def _linear(beta, features):
    return fsum([beta[0], *(w*x for w, x in zip(beta[1:], features, strict=True))])


def _fit_check(training, state):
    train = [r for r in training if r["nonempty"]]
    _check(train, "no training proposals")
    rate = sum(r["correct"] for r in train)/len(train)
    knots, levels = _calibration(train)
    _equal(state.rate, rate, "training rate")
    _check(tuple(state.knots) == knots and len(state.levels) == len(levels), "isotonic support")
    for a, b in zip(state.levels, levels, strict=True):
        _equal(a, b, "isotonic level")
    # The objective is strictly convex. Its unsigned score equations verify
    # the optimum without reproducing the optimizer, including the intercept.
    beta = tuple(state.coefficients)
    _check(len(beta) == 11 and all(_numeric(w) for w in beta), "ridge coefficients")
    residuals = []
    for r in train:
        z = _linear(beta, r["features"])
        _check(isfinite(z), "linear predictor")
        probability = 1/(1+exp(-z)) if z > -700 else 0.
        residuals.append(probability - r["correct"])
    gradient = [beta[0] + fsum(residuals)]
    for j in range(10):
        gradient.append(beta[j+1] + fsum(r["features"][j]*v for r, v in zip(train, residuals)))
    norm = max(map(abs, gradient))
    tolerance = (len(train)+4)*ulp(1.)
    _check(_numeric(state.gradient_inf) and 0 <= state.gradient_inf <= 1e-10 and
           norm <= 1e-10 + tolerance and abs(norm-state.gradient_inf) <= tolerance,
           "penalized gradient")
    return rate, knots, levels, beta, norm


def _probabilities(features, rate, knots, levels, beta):
    if features is None:
        return dict.fromkeys(METHODS, 0.)
    x = tuple(map(float, features))
    z = _linear(beta, x)
    t = exp(-abs(z))
    ridge = t/(1+t) if z < 0 else 1/(1+t)
    return dict(zip(METHODS, (rate, x[1], x[0], x[2], _interpolate(knots, levels, x[2]), ridge)))


def _review(rows, predicted, method):
    # Bucket equal computed distances, then break exact ties by query pseudonym.
    n = len(rows)
    bucket, losses, errors = {}, [], set()
    false = 0
    for r in rows:
        q = r["q"]
        p = predicted[q][method]
        _check(_numeric(p) and 0 <= p <= 1 and (r["nonempty"] or p == 0), "probability")
        losses.append((p-int(r["correct"]))**2)
        if (p > .5) != r["correct"]:
            errors.add(q)
            false += not r["correct"]
        if r["nonempty"]:
            bucket.setdefault(abs(.5-p), []).append(q)
    budget = n//10
    queue, tie = [], False
    for d in sorted(bucket):
        remaining = budget-len(queue)
        if not remaining:
            break
        group = bucket[d]
        tie = len(group) > remaining
        queue.extend(sorted(group)[:remaining])
    covered = sum(q in errors for q in queue)
    ceiling = min(len(errors), budget)
    room = ceiling-covered
    _check(len(queue) == min(budget, sum(r["nonempty"] for r in rows)) and
           0 <= covered <= ceiling, "comparable budget")
    return dict(brier=fsum(losses)/n, errors=len(errors), false_match=false,
                missed=len(errors)-false, budget=budget, reviewed=len(queue),
                covered=covered, maximum=ceiling, room=room, possible=room >= (n+99)//100,
                cutoff_tie=tie, queue=sha256(_encode(queue)).hexdigest())


def _population(rows, predicted):
    if not rows:
        return None
    journals = Counter(r["journal"] for r in rows)
    flow = Counter((r["available"], r["nonempty"], r["correct"]) for r in rows)
    right, wrong, empty = flow[True, True, True], flow[True, True, False], flow[True, False, False]
    distractor, none = flow[False, True, False], flow[False, False, False]
    _check(right+wrong+empty+distractor+none == len(rows), "case partition")
    return dict(size=len(rows), journals=len(journals), largest=max(journals.values()),
                absent=distractor+none, present=right+wrong+empty, present_correct=right,
                present_wrong=wrong, present_empty=empty, absent_proposed=distractor,
                absent_empty=none, proposals=right+wrong+distractor,
                methods={m: _review(rows, predicted, m) for m in METHODS})


def verify(rows, report, state):
    """Verify the projection from feature rows onward. Pass the fitted 2019 state."""
    years = _split(rows)
    rate, knots, levels, beta, norm = _fit_check(years[2019], state)
    expected, previous, predictions = {}, set(), sha256()
    for year, cohort in years.items():
        estimates = {r["q"]: _probabilities(r["features"], rate, knots, levels, beta)
                     for r in cohort}
        predictions.update(_encode(estimates))
        venues = {r["journal"] for r in cohort}
        expected[str(year)] = dict(all=_population(cohort, estimates),
                                   literal=_population([r for r in cohort if r["literal"]], estimates),
                                   earlier_journals=len(venues.intersection(previous)))
        previous.update(venues)
    _equal(report["years"], expected, "years")
    _check(report["source"] == sha256(_encode(rows)).hexdigest(), "source commitment")
    _check(report["predictions"] == predictions.hexdigest(), "prediction commitment")
    scores = expected["2020"]["all"]["methods"]
    selected = min(METHODS, key=lambda m: scores[m]["brier"])
    _equal(report["selected"], selected, "2020 selection")
    final = expected["2021"]["all"]
    room = final["methods"][selected]["room"]
    possible = 100*room >= final["size"]
    _equal(report["review_possible"], possible, "2021 stop rule")
    return dict(queries=len(rows), gradient_inf=norm, selected=selected,
                review_possible=possible, room=room, denominator=final["size"])
