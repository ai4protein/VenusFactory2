"""Independent integer reconstruction of the 12 feedback-operator comparisons.

Pure standard library. No fitting, panel access or calls to the primary scorer.
"""
from __future__ import annotations

from fractions import Fraction
from math import cos, isfinite, pi, sin, sqrt, tan


PATHS = tuple(str(i) for i in range(1, 13))
BRANCHES = ("reject", "accept", "rollback")
FIXED = ("empty", "empirical", "prior4", "all", "none")
METHODS = (*FIXED, "install", "aligned", "shuffled", *BRANCHES)
PRACTICAL = ("g1", "g3", "empty", "empirical", "prior4", "install", "shuffled")
GAINS = ("gain_g1", "gain_g3")
TESTS = (*PRACTICAL, *BRANCHES, *GAINS)
DEN = 80*200


def _check(condition, detail):
    if not condition:
        raise ValueError(detail)


def _equal(observed, expected, detail):
    _check(type(observed) in (float, int) and isfinite(observed)
           and abs(observed-expected) <= 1e-10, detail)


def _vector(observed, expected, detail):
    _check(isinstance(observed, (list, tuple)) and len(observed) == len(expected), detail)
    for i, (value, target) in enumerate(zip(observed, expected)):
        _equal(value, target, f"{detail} index {i}")


def _critical():
    """t(11) by bisection after t = sqrt(11) tan(theta).

    The transformed density is proportional to cos(theta)**10. Integrate
    by parts from zero and divide by the integral over the positive half.
    The central probability is 1 - 0.05/12.
    """
    def integral(x):
        total = x
        for k in (2, 4, 6, 8, 10):
            total = ((k-1)*total+sin(x)*cos(x)**(k-1))/k
        return total

    lo, hi = 0., pi/2
    target = (1-1/240)*integral(hi)
    for _ in range(64):
        mid = (lo+hi)*.5
        if integral(mid) < target:
            lo = mid
        else:
            hi = mid
    return sqrt(11)*tan((lo+hi)*.5)


def _units(x):
    _check(type(x) in (float, int) and isfinite(x) and 0 <= x <= 100, "Invalid group loss")
    raw = round(x*DEN)
    _check(abs(raw-x*DEN) < 1e-8, "Loss does not have the common integer denominator")
    return raw


def _recover(levels, n):
    _check(type(levels) is dict and set(levels) == set(METHODS), "Missing or extra method")
    raw = {}
    for name in METHODS:
        data = levels[name]
        _check(isinstance(data, dict) and set(data) == set(PATHS), "Incorrect trajectory set")
        curves = raw[name] = {}
        for path in PATHS:
            series = data[path]
            _check(isinstance(series, list) and len(series) == 6
                   and all(isinstance(row, list) and len(row) == n for row in series), "Invalid curve")
            curves[path] = [[_units(v) for v in row] for row in series]
            if name in FIXED:
                _check(all(row == curves["1"][0] for row in curves[path]), "Fixed baseline moved")
            else:
                _check(curves[path][0] == raw["empty"]["1"][0], "Unequal initialization")
    return raw


def _support(info, n, empty):
    _check(info.get("opportunities") == 80*n, "Opportunity count")
    signs, capacities = info["sign_groups"], info["positive_capacity_pp"]
    _check(set(signs) == {f"{k}_{s}" for k in BRANCHES for s in ("positive", "negative")}
           and all(type(v) is int and 0 <= v <= n for v in signs.values()), "Invalid sign support")
    _check(set(capacities) == set(BRANCHES), "Missing capacity")
    for k, v in capacities.items():
        _check(type(v) in (int, float) and isfinite(v) and 0 <= v <= 100
               and (v > 0) == (signs[k+"_positive"] > 0), "Inconsistent positive capacity")
    floor = info["perfect_switch_floor_pp"]
    _equal(floor, empty-sum(capacities.values()), "Inconsistent perfect switch floor")
    _check(floor >= 0, "Negative perfect switch floor")
    return n >= 200 and min(signs.values()) >= 20


def _margins(raw, n):
    """Accumulate paired effects before any division or rounding."""
    per_path = {k: [0]*12 for k in TESTS}
    per_group = {k: [0]*n for k in TESTS}
    differing = {k: set() for k in TESTS}
    for j, path in enumerate(PATHS):
        here = {k: matrix[path] for k, matrix in raw.items()}
        aligned = here["aligned"]
        for g in range(6):
            for i in range(n):
                expected = here["shuffled"][g][i]+2*aligned[g][i]
                _check(sum(here[k][g][i] for k in BRANCHES) == expected, "Nonadditive branch effects")
        for i, target in enumerate(aligned[5]):
            differences = {k: here[k][5][i]-target for k in (*PRACTICAL[2:], *BRANCHES)}
            for g in (1, 3):
                earlier = aligned[g][i]
                differences[f"g{g}"] = earlier-target
                differences[f"gain_g{g}"] = differences["shuffled"]+earlier-here["shuffled"][g][i]
            for key, value in differences.items():
                per_path[key][j] += value
                per_group[key][i] += value
                if value:
                    differing[key].add(path)
    return per_path, per_group, differing


def _axis(values, cells):
    """Marginal mean variance from the first two integer moments."""
    m, total = len(values), sum(values)
    scale = cells*DEN
    variance = Fraction(m*sum(v*v for v in values)-total**2, (m-1)*(m*scale)**2)
    means = [v/scale for v in values]
    deletions = [(total-v)/((m-1)*scale) for v in values]
    return variance, means, deletions


def _contrast(key, rows, columns, differing, reported, critical):
    _check(sum(rows) == sum(columns), "Marginal totals disagree")
    pp = sum(rows)/(len(rows)*len(columns)*DEN)
    path_var, paths, drop_path = _axis(rows, len(columns))
    group_var, groups, drop_group = _axis(columns, len(rows))
    half = critical*sqrt(path_var+group_var)
    bounds = [pp-half, pp+half]
    for name, expected in (("pp", pp), ("path_se", sqrt(path_var)), ("group_se", sqrt(group_var))):
        _equal(reported.get(name), expected, key+" "+name)
    for name, expected in (("by_path", paths), ("by_group", groups), ("leave_path", drop_path),
                           ("leave_group", drop_group), ("adjusted", bounds)):
        _vector(reported.get(name), expected, key+" "+name)
    threshold = .01 if key in PRACTICAL else 0.
    return dict(pp=pp, adjusted=bounds, path_se=sqrt(path_var), group_se=sqrt(group_var),
                leave_path_range_pp=[min(drop_path), max(drop_path)],
                leave_group_range_pp=[min(drop_group), max(drop_group)],
                nonzero_paths=sum(v != 0 for v in rows), any_difference_paths=len(differing),
                positive_paths=sum(v > 0 for v in rows), negative_paths=sum(v < 0 for v in rows),
                lower_must_exceed_pp=threshold, decision="ACCEPT" if bounds[0] > threshold else "REJECT")


def verify(levels, info, summary):
    """Check all means, trajectories, intervals, deletions and protocol decisions.

    The supplied sign counts can be checked for consistency and eligibility.
    Their independent reconstruction requires the observations, not just losses.
    """
    n = info["groups"]
    _check(type(n) is int and n >= 2, "Insufficient groups for marginal inference")
    raw = _recover(levels, n)
    _check(set(summary["means"]) == set(METHODS) and set(summary["contrasts"]) == set(TESTS),
           "Wrong comparison family")
    totals = {k: [sum(sum(path[g]) for path in data.values()) for g in range(6)] for k, data in raw.items()}
    denominator = DEN*12*n
    for k, curve in totals.items():
        _vector(summary["means"][k], [v/denominator for v in curve], "Mean "+k)
    aligned = totals["aligned"]
    advantage = [totals["shuffled"][i]-aligned[i] for i in range(6)]
    _vector(summary["alignment"], [v/denominator for v in advantage], "Alignment")
    support = _support(info, n, totals["empty"][0]/denominator)
    critical = _critical()
    rows, columns, differing = _margins(raw, n)
    checks = {k: _contrast(k, rows[k], columns[k], differing[k], summary["contrasts"][k], critical)
              for k in TESTS}
    passed = {k for k, v in checks.items() if v["decision"] == "ACCEPT"}
    useful = support and passed.issuperset(PRACTICAL)
    three = useful and passed.issuperset(BRANCHES)
    loss_increases = [g for g in range(2, 6) if aligned[g] > aligned[g-1]]
    advantage_decreases = [g for g in range(2, 6) if advantage[g] < advantage[g-1]]
    late = aligned[5] < aligned[3] and advantage[5] > advantage[3]
    sustained = three and passed.issuperset(GAINS) and not loss_increases and not advantage_decreases and late
    criteria = dict(support=support, useful=useful, all_actions=three, sustained=sustained)
    _check(_same_flags(summary["criteria"], criteria), "Incorrect protocol conclusions")
    return dict(methods=11, paths=12, groups=n, losses=11*12*6*n, means=66,
                comparisons=12, deletion_estimates=12*(12+n), additivity_cells=12*6*n,
                critical_t11=critical, contrasts=checks, criteria=criteria,
                loss_increases=loss_increases, advantage_decreases=advantage_decreases,
                strict_late_improvement=late, decision="ACCEPT" if sustained else "REJECT",
                scope="Endpoint decisions test only their lower limits. Overall acceptance requires "
                      "sign support, all lower limits and both trajectory conditions. Nonzero paths "
                      "have nonzero signed path means. Any-difference paths include cancellation. "
                      "Sign counts are supplied and require separate observation-level verification.")


def _same_flags(observed, expected):
    return type(observed) is dict and set(observed) == set(expected) and all(
        observed[k] is v for k, v in expected.items())
