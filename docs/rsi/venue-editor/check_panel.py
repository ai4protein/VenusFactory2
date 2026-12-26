"""Independent article-weighted panel and logistic stationarity checks.

Only caller-supplied arrays of plain Python values are used. No file access.
After the fixed five-decimal probability step, all means are computed as
ratios of integers. A neighboring integer is accepted only across a rounding
boundary within 0.00001 billionths, to allow for binary64 summation.
"""
from math import exp, fsum, isfinite, lcm, log


_MODELS = ("title", "adjusted")
_P = 100_000
_UNIT = 10**9
_HALF_SCALE = 100_000
_DEN = (_P**3, _P**4)*3 + (_P**2,)


def _check(ok, message):
    if not ok:
        raise ValueError(message)


def _models(models):
    _check(set(models) == set(_MODELS), "Parent names")
    for name, model in models.items():
        beta, offsets = model["beta"], model["offsets"]
        _check(len(beta) == 15 and type(offsets) is dict, "Coefficient dimensions")
        _check(name != "title" or not offsets, "Unexpected title model offsets")
        _check(all(type(x) in (float, int) and isfinite(x) for x in beta)
               and all(type(x) in (float, int) and isfinite(x) for x in offsets.values()),
               "Nonfinite parameters")


def _article(row, flags, column):
    terms = row["topics"]
    count = len(terms)
    _check(count > 0 and len(flags) == count, "Article assignment count")
    volume = log(count)
    length = log(1+row["words"])
    for term, pair in zip(terms, flags, strict=True):
        _check(len(pair) == 2 and all(type(x) is bool for x in pair)
               and (pair[0] or not pair[1]), "Inconsistent flags")
        key, words, exact, stems, matched, grams, shared, phrase, protein = term
        _check(words > 0 and 0 <= exact <= words and 0 <= matched <= stems
               and 0 <= shared <= grams and protein in (0, 1) and phrase in (0, 1),
               "Invalid title features")
        fraction = exact/words
        trigram = shared/grams if grams else 0.
        features = (1., volume, length, log(words), fraction,
                    matched/stems if stems else 0., trigram,
                    float(exact > 0), float(matched > 0), float(exact == words),
                    phrase, protein, fraction*protein, volume*fraction, trigram*trigram)
        group = 0 if protein else (2 if not (matched or exact) else 1)
        yield key, features, group, int(pair[column])


def _probability(model, term, features):
    dot = fsum(x*b for x, b in zip(features, model["beta"], strict=True))
    eta = dot + model["offsets"].get(term, 0.)
    return 1./(1.+exp(min(40., max(-40., -eta))))


def _blocks(rows):
    seen = set()
    sizes = []
    for start in range(0, len(rows), 24):
        chunk = rows[start:start+24]
        journal = chunk[0]["journal"]
        _check(journal and len(chunk) == 24 and all(r["journal"] == journal for r in chunk),
               "Incomplete or mixed journal block")
        if start == 0 or rows[start-1]["journal"] != journal:
            _check(journal not in seen, "Noncontiguous journal")
            sizes.append(0)
            seen.add(journal)
        sizes[-1] += 1
    return sizes


def _rounding(numerator, denominator, actual, audit, field):
    _check(type(actual) is int, field+" requires integers")
    lower, remainder = divmod(numerator*_UNIT, denominator)
    twice = 2*remainder
    nearest = lower + int(twice > denominator or (twice == denominator and lower % 2))
    audit["values"] += 1
    audit["exact_half"] += int(twice == denominator)
    if actual != nearest:
        distance = abs(twice-denominator)
        _check(actual in (lower, lower+1) and distance*_HALF_SCALE <= 2*denominator,
               field+" value mismatch")
        audit["alternate_rounding"] += 1
        audit["max_distance_from_half"] = max(audit["max_distance_from_half"],
                                               distance/(2*denominator))


def _compare(articles, values, audit, field, *, loss=False):
    # Article i has its own denominator, the number of assigned descriptors.
    base = lcm(*(size for size, _ in articles))
    if loss:
        indices = (6,)
        reported = [values]
    else:
        _check(len(values) == 3 and all(len(pair) == 2 for pair in values), field+" strata")
        indices = range(6)
        reported = [n for pair in values for n in pair]
    for k, actual in zip(indices, reported, strict=True):
        top = sum(sums[k]*(base//size) for size, sums in articles)
        bottom = _DEN[k]*len(articles)*base
        _rounding(top, bottom, actual, audit, field)


def verify(rows, labels, models, column, panel):
    """Validate two model panels in the supplied article order, without fitting."""
    _models(models)
    _check(len(rows) == len(labels) > 0 and type(column) is int and column in (0, 1),
           "Panel inputs")
    counts = _blocks(rows)
    _check(panel["blocks"] == counts and all(type(n) is int for n in panel["blocks"]),
           "Journal block counts")
    n = sum(counts)
    fields = {"statistics": 8, "quarters": 4, "parents": 6}
    for field, length in fields.items():
        _check(set(panel[field]) == set(_MODELS) and all(
            len(group) == n and all(len(block) == length for block in group)
            for group in panel[field].values()), field+" dimensions")
    audit = dict(values=0, exact_half=0, alternate_rounding=0,
                 max_distance_from_half=0., tolerance_in_billionths=1/_HALF_SCALE)
    pred_count = 0
    near_half = 0
    intervals = ((0, 6), (6, 12), (12, 14), (14, 16), (16, 18),
                 (18, 20), (20, 22), (22, 24))
    for block in range(n):
        articles = {name: [] for name in _MODELS}
        for i in range(24*block, 24*(block+1)):
            totals = {name: [0]*7 for name in _MODELS}
            for term, features, group, outcome in _article(rows[i], labels[i], column):
                for name in _MODELS:
                    value = _P*_probability(models[name], term, features)
                    p = round(value)
                    pred_count += 1
                    near_half += abs(abs(value-p)-.5) <= 1e-8
                    resid = outcome*_P-p
                    shift = p*(_P-p)
                    accum = totals[name]
                    accum[2*group] += 2*resid*shift
                    accum[2*group+1] += shift*shift
                    accum[6] += resid*resid
            for name in _MODELS:
                articles[name].append((len(labels[i]), totals[name]))
        for name, data in articles.items():
            for j, (start, stop) in enumerate(intervals):
                _compare(data[start:stop], panel["statistics"][name][block][j],
                         audit, name+" statistics")
                if j >= 2:
                    _compare(data[start:stop], panel["parents"][name][block][j-2],
                             audit, name+" Brier", loss=True)
            for j in range(4):
                _compare(data[3*j:3*j+3], panel["quarters"][name][block][j],
                         audit, name+" quarters")
    return dict(verified=True, journals=len(counts), blocks=n, articles=len(rows),
                probabilities=pred_count, predictions_near_half=near_half, rounding=audit)


def verify_fit(rows, labels, models):
    """Check the unrounded logistic score equations on the primary training flag.

    A coefficient rounded to ten decimals perturbs its corresponding logit
    by at most 5e-11 times the magnitude of its feature. The logistic slope
    is at most 1/4. Propagate that bound through each weighted score and
    the unit ridge penalty, adding a small solver and arithmetic allowance.
    """
    _models(models)
    _check(len(rows) == len(labels) > 0, "Training inputs")
    terms = {x[0] for r in rows for x in r["topics"]}
    _check(terms == models["adjusted"]["offsets"].keys(), "Training vocabulary")
    unit_error = 5.01e-11
    floor = 2e-8
    result = {}
    for name in _MODELS:
        model = models[name]
        adjusted = name == "adjusted"
        grad = [0., *(-x for x in model["beta"][1:])]
        limit = [floor] + [floor+unit_error]*14
        term_grad = {k: -v for k, v in model["offsets"].items()}
        term_limit = dict.fromkeys(term_grad, floor+unit_error)
        for row, truth in zip(rows, labels, strict=True):
            for term, features, _, y in _article(row, truth, 0):
                error = (y-_probability(model, term, features))/len(truth)
                allowance = (unit_error*(fsum(map(abs, features))+int(adjusted))/4
                             + 5e-13)/len(truth)
                for j, x in enumerate(features):
                    grad[j] += x*error
                    limit[j] += abs(x)*allowance
                if adjusted:
                    term_grad[term] += error
                    term_limit[term] += allowance
        ratio = max(abs(g)/tol for g, tol in zip(grad, limit, strict=True))
        ratio = max(ratio, max((abs(v)/term_limit[k] for k, v in term_grad.items()), default=0.))
        _check(ratio <= 1, name+" first-order residual")
        result[name] = dict(beta_max_abs=max(map(abs, grad)),
                            offset_max_abs=max(map(abs, term_grad.values()), default=0.),
                            max_tolerance_ratio=ratio, beta_max_tolerance=max(limit),
                            offset_max_tolerance=max(term_limit.values(), default=0.))
    return dict(verified=True, articles=len(rows), terms=len(terms), models=result,
                parameter_rounding_bound=unit_error, absolute_allowance=floor)
