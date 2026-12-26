"""Scalar replay of the historical development screen. Standard library only."""
from fractions import Fraction
from itertools import product
import json
from math import fsum, isclose, isfinite
from pathlib import Path
from statistics import stdev

ROOT = Path(__file__).resolve().parent
SCALE = 10**9
PARENTS = ("adjusted", "title")
STEPS = (1/16, 1/8, 1/4, 1/2, 1.)
GRID = tuple(product(STEPS, (0., *STEPS)))
FIXED = {
    "unchanged": (0, 0), "pooled": (0, 1), "stratified": (1, 0),
    "quarter": (1/4, 0), "partial": (1/8, 1/8), "agree": (1/2, 0),
}


def _require(ok, why):
    if not ok:
        raise ValueError(why)


def _journals(counts):
    _require(len(counts) >= 2 and all(type(x) is int and x > 0 for x in counts),
             "need at least two nonempty journals")
    sections = []
    for n in counts:
        start = sections[-1].stop if sections else 0
        sections.append(range(start, start+n))
    return sections


def _features(row):
    """Construct three predictor vectors from F alone. None marks no curvature."""
    left, right = row[:2]
    pairs = [(a+c, b+d) for (a,b),(c,d) in zip(left, right, strict=True)]

    def opt(linear, quadratic):
        return max(-2., min(2., linear/(2*quadratic))) if quadratic else 0.

    m = opt(sum(l for l,_ in pairs), sum(q for _,q in pairs))
    out = []
    for k, (lin, quad) in enumerate(pairs):
        if not quad:
            out.append(None)
            continue
        d = opt(lin, quad)
        agree = opt(*left[k])*opt(*right[k]) > 0
        curvature = quad * (500/SCALE)
        out.append((1., d, m, d*curvature/25, m*curvature/25, d*agree,
                    d*abs(d), d*(k == 0), d*(k == 1)))
    return out


def _fit(rows, features, groups):
    """Solve the nine normal equations, weighting each journal equally."""
    equations = [[0.] * 10 for _ in range(9)]
    for j in range(9):
        equations[j][j] = 0.0001
    for group in groups:
        divisor = 6 * len(groups) * len(group) * SCALE
        for i in group:
            for k, x in enumerate(features[i]):
                if x is None:
                    continue
                q = sum(half[k][1] for half in rows[i][2:]) / divisor
                l = sum(half[k][0] for half in rows[i][2:]) / (2*divisor)
                for j, xj in enumerate(x):
                    for t, xt in enumerate(x):
                        equations[j][t] += q*xj*xt
                    equations[j][9] += l*xj
    for i in range(9):
        pivot = max(range(i, 9), key=lambda r: abs(equations[r][i]))
        equations[i], equations[pivot] = equations[pivot], equations[i]
        row = equations[i]
        _require(row[i] != 0, "singular regularized system")
        normalized = [v/row[i] for v in row]
        for j, other in enumerate(equations):
            if j != i:
                equations[j] = [v - other[i]*u for v,u in zip(other, normalized, strict=True)]
        equations[i] = normalized
    return [round(r[-1], 10) for r in equations]


def _edit(x, mode, parameters):
    if x is None:
        return 0
    if mode == "regression":
        value = fsum(a*b for a,b in zip(parameters, x, strict=True))
    elif mode == "agree":
        value = x[5]/2
    else:
        local, pooled = parameters
        value = local*x[1] + pooled*x[2]
    return round(10_000*max(-1., min(1., value)))


def _gain(half, delta):
    # Keep the three signed numerators together. Round half away from zero.
    raw = sum(d*(10_000*lin - d*quad) for d,(lin,quad) in zip(delta, half, strict=True))
    magnitude = (abs(raw) + 50_000_000)//100_000_000
    return -magnitude if raw < 0 else magnitude


def _decision(row, x, mode, params):
    edit = [_edit(item, mode, params) for item in x]
    half = [_gain(pair, edit) for pair in row[2:]]
    a, b, c = (half[i]+half[i+1] for i in (0, 2, 4))
    action = "R" if a <= 0 else ("W" if a+b <= 0 else "A")
    value = {"R": 0, "W": b, "A": b+c}[action]
    # Each numeric result has four half-periods in its denominator.
    return 2*c, value, max(0, b, b+c)-value, action


def _average(cases, groups, column):
    return [Fraction(sum(cases[i][column] for i in group), 4*len(group)) for group in groups]


def _describe(cases, groups):
    output = {}
    for k, label in enumerate(("proposed", "deployed", "regret")):
        # Convert each journal separately for the six-place published report.
        # Even a half-unit rounding tie can move if converted after pooling.
        means = [float(v)/100_000 for v in _average(cases, groups, k)]
        total = 0.
        for value in means:
            total += value
        output[label] = dict(bp=round(total/len(means), 6),
                             sd=round(stdev(means), 6),
                             positive=sum(v > 0 for v in means), negative=sum(v < 0 for v in means))
    for action in "RWA":
        selected = {i for i,case in enumerate(cases) if case[3] == action}
        # A journal can witness both signs in different blocks. Exclude zeros.
        output[action] = dict(
            count=len(selected),
            positive=sum(any(i in selected and cases[i][0] > 0 for i in group) for group in groups),
            negative=sum(any(i in selected and cases[i][0] < 0 for i in group) for group in groups))
    return output


def _parent(rows, loss, groups):
    n = groups[-1].stop
    _require(len(rows) == len(loss) == n, "input block count")
    for row, baseline in zip(rows, loss, strict=True):
        _require(len(baseline) == 6 and all(type(v) is int and 0 <= v <= SCALE for v in baseline),
                 "expected six parent loss numerators")
        _require(len(row) == 8 and all(len(half) == 3 for half in row), "input dimensions")
        for half in row:
            for l,q in half:
                _require(type(l) is type(q) is int and abs(l) <= SCALE and 0 <= q <= SCALE,
                         "invalid loss coefficients")
    journal_losses = [Fraction(sum(sum(loss[i][2:]) for i in group), 4*len(group)*SCALE)
                      for group in groups]
    features = [_features(row) for row in rows]

    def evaluate(mode, params):
        return [_decision(row, f, mode, params) for row,f in zip(rows, features, strict=True)]

    options = {k: _describe(evaluate(k, pair), groups) for k,pair in FIXED.items()}
    coeff = _fit(rows, features, groups)
    options["regression"] = _describe(evaluate("regression", coeff), groups)
    grid = {}
    winners = {}
    for d,m in GRID:
        cases = evaluate("mixture", (d,m))
        for col, key in enumerate(("offer", "deploy")):
            value = sum(_average(cases, groups, col))/len(groups)
            if key not in winners or value > winners[key]:
                winners[key] = value
                program = dict(edit=["add", ["mul", d, "d"], ["mul", m, "m"]],
                               trial="a", keep=["add", "a", "b"])
                grid[key] = dict(score=float(value), program=program)
                options["grid_"+key] = _describe(cases, groups)
    minimum = min(options["quarter"][a][s] for a in "RWA" for s in ("positive", "negative"))
    return dict(brier=float(sum(journal_losses)/len(groups)), reports=options,
                models=dict(regression=coeff, grid=grid), support=minimum, adequate=minimum >= 6)


def _compare(expected, observed, path="summary"):
    if isinstance(expected, dict):
        _require(type(observed) is dict and set(expected) == set(observed), path+" keys")
        for k, value in expected.items():
            _compare(value, observed[k], path+"."+k)
        return
    if isinstance(expected, list):
        _require(type(observed) is list and len(expected) == len(observed), path+" length")
        for i, value in enumerate(expected):
            _compare(value, observed[i], f"{path}[{i}]")
        return
    if isinstance(expected, float):
        # The ridge fit is published to ten decimals. Grid scores retain
        # floating-point means in billionths. All six-place reports are exact.
        tol = 1.01e-10 if ".regression[" in path else 1e-12
        relative = 1e-13 if path.endswith(".score") else 0.
        ok = (type(observed) in (float, int) and isfinite(observed)
              and isclose(expected, observed, rel_tol=relative, abs_tol=tol))
    else:
        ok = type(expected) is type(observed) and expected == observed
    _require(ok, f"{path}: expected {expected!r}, observed {observed!r}")


def verify(panel, summary):
    """Recompute all grid choices, reference fits and both quarter-rule checks."""
    groups = _journals(panel["blocks"])
    parents = {name: _parent(panel["statistics"][name], panel["parents"][name], groups)
               for name in PARENTS}
    expected = dict(n_journals=len(groups), n_blocks=groups[-1].stop, by_parent=parents)
    _compare(expected, summary)
    return dict(verified=True, journals=len(groups), blocks=groups[-1].stop,
                models=sum(len(x["reports"]) for x in parents.values()),
                grid_candidates=len(GRID)*len(PARENTS),
                minimum_support={k: v["support"] for k,v in parents.items()},
                adequate=all(v["adequate"] for v in parents.values()))


if __name__ == "__main__":
    data = json.loads((ROOT/"development.json").read_bytes())
    report = json.loads((ROOT/"support.json").read_bytes())
    print(json.dumps(verify(data, report), sort_keys=True))
