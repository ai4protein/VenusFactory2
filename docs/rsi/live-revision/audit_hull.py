"""Independent exact certificates for the operational and convex hindsight bounds.

No optimization or access to individual observations is needed. A supporting
hyperplane certifies global optimality on each simplex, including singular faces.
"""
from fractions import Fraction
from hashlib import sha256
from itertools import combinations, product
import json


WAVES = ((6, 7), (10, 11), (14, 15), (18, 19))
ENDPOINTS = ((0, 0),) + tuple((j, k) for j in range(1, 5) for k in (0, j))
SCORES = ("fixed", "single", "flex", "free", "eb")


def _check(ok, label):
    if not ok:
        raise ValueError("Hull certificate failed at " + label)


def _number(text):
    _check(type(text) is str, "rational type")
    value = Fraction(text)
    _check(str(value) == text, "canonical rational")
    return value


def _psd(matrix, n):
    """Eliminate positive pivots. A zero pivot requires a zero residual row."""
    block = [list(row) for row in matrix]
    rank = 0
    for j in range(5):
        pivot = block[j][j]
        _check(pivot >= 0, "negative pivot")
        if not pivot:
            _check(not any(block[j][j:]), "nonzero row at a zero pivot")
            continue
        rank += 1
        for a in range(j+1, 5):
            for b in range(a, 5):
                block[a][b] -= block[j][a]*block[j][b]/pivot
    _check(rank <= n, "rank exceeds the number of observations")


def _window(stats):
    n, e, distances = stats["n"], stats["errors"], stats["distances"]
    _check(type(n) is int and n > 0 and type(e) is list and len(e) == 7
           and type(distances) is list and len(distances) == 10
           and all(type(x) is int and 0 <= x <= n*10**12 for x in e+distances),
           "window moments")
    scale = n*10**8
    gram = [[Fraction(0)]*5 for _ in range(5)]
    for i in range(5):
        gram[i][i] = Fraction(e[i], scale)
    for (i, j), d in zip(combinations(range(5), 2), distances, strict=True):
        twice = e[i]+e[j]-d
        # Products of two residuals are nonnegative for binary outcomes.
        _check(twice >= 0 and twice % 2 == 0, "invalid residual product")
        gram[i][j] = gram[j][i] = Fraction(twice, 2*scale)
    _psd(gram, n)
    return gram, Fraction(e[6], scale)


def _certificate(gram, weights, name):
    _check(type(weights) is list and len(weights) == len(gram), name+" dimension")
    w = tuple(map(_number, weights))
    _check(min(w) >= 0 and sum(w) == 1, name+" simplex")
    # The directional derivative towards vertex i is twice (Gw[i] - w'Gw).
    slopes = [sum(a*b for a, b in zip(row, w, strict=True)) for row in gram]
    value = sum(a*b for a, b in zip(w, slopes, strict=True))
    for share, slope in zip(w, slopes, strict=True):
        _check(slope >= value and (share == 0 or slope == value), name+" gradient support")
    return value


def _verify_wave(b, c, result):
    _check(type(result) is dict and set(result) == {*SCORES, "flex_weights", "free_weights"},
           "wave fields")
    trial, eb_b = _window(b)
    audit, eb_c = _window(c)
    joint = [[(trial[i][u]+audit[j][v])/2 for u, v in ENDPOINTS] for i, j in ENDPOINTS]
    base = joint[0][0]
    single = min(joint[i][i] for i in range(9))
    # Each of four quarters chooses q in both windows, a trial only, or
    # continued use. All 81 points are convex combinations of joint vertices.
    fixed = min(sum(joint[i][j] for i in point for j in point)/16
                for point in product((0, 1, 2), (0, 3, 4), (0, 5, 6), (0, 7, 8)))
    flex = _certificate(joint, result["flex_weights"], "joint")
    free = result["free_weights"]
    _check(type(free) is list and len(free) == 2, "independent windows")
    unlocked = (_certificate(trial, free[0], "trial")+_certificate(audit, free[1], "audit"))/2
    expected = dict(fixed=base-fixed, single=base-single, flex=base-flex,
                    free=base-unlocked, eb=base-(eb_b+eb_c)/2)
    for key in SCORES:
        _check(_number(result[key]) == expected[key], key+" objective")
    # Fixed quarters and a single full-weight candidate are incomparable.
    # EB need not be inside either hull.
    _check(0 <= expected["fixed"] <= expected["flex"] <= expected["free"] <= base
           and 0 <= expected["single"] <= expected["flex"], "hull inclusion")


def verify(bank, results):
    """Verify four b,c pairs per panel. Inputs are decoded public JSON objects."""
    try:
        _check(type(results) is dict and set(results) == {"source", "panels"}, "report fields")
        raw = (json.dumps(bank, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()
        _check(results["source"] == sha256(raw).hexdigest(), "bank digest")
        inputs, outputs = bank["panels"], results["panels"]
        _check(type(inputs) is list and inputs and type(outputs) is list
               and len(inputs) == len(outputs), "panel count")
        for panel, certificates in zip(inputs, outputs, strict=True):
            windows = panel["windows"]
            _check(type(windows) is list and len(windows) == 20 and type(certificates) is list
                   and len(certificates) == 4, "panel dimensions")
            for (b, c), cert in zip(WAVES, certificates, strict=True):
                _verify_wave(windows[b], windows[c], cert)
    except (KeyError, IndexError, TypeError, ZeroDivisionError, OverflowError) as exc:
        raise ValueError("Malformed hull certificate") from exc
    return dict(panels=len(inputs), waves=4*len(inputs), certificates=12*len(inputs))
