"""Post hoc withdrawal allocation diagnostic for the two sealed review panels.

Run from the repository root with Python -E -S -B. The default writes a
deterministic JSON document to stdout. --self-test needs no archive files.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import sys


HERE = Path(__file__).resolve()
STUDY = HERE.parents[1]
ROOT = STUDY.parents[2]
ARMS = ("inherit", "common_inherit")
CHAINS = range(1, 7)
GENERATIONS = range(6)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def divide(numerator, denominator):
    if not denominator:
        return dict(value=None, status="undefined_zero_denominator")
    return dict(value=float(Fraction(numerator, denominator)), status="defined")


def withdraw(rule, x, y):
    """Conditional on admission. The original review withdraws on equality."""
    require(x > 0, "Cannot withdraw a refused proposal")
    cut = rule["cut"]
    for lo, hi, lower, upper, delta in rule["regions"]:
        if lo <= x <= hi and lower <= y <= upper:
            cut += delta
    return rule["carry"]*(x-y) <= 100*(cut-y)


def trial_set(cases):
    """One group and held-out supplier half. Keep refusals in the denominator."""
    bins = defaultdict(Counter)
    cost = 0
    for (x, y, z), weight in cases.items():
        require(type(weight) is int and weight > 0, "Invalid multiplicity")
        if x > 0:
            bins[x][y, z] += weight
            cost += weight*(max(0, -y)+max(0, -z))
        else:
            cost += weight*(max(0, y)+max(0, z))
    return cost, bins


def stratum(rule, x, observations):
    """Exact expectation under uniform sampling without replacement at fixed w."""
    n = w = total_z = withdrawn_z = 0
    for (y, z), weight in observations.items():
        n += weight
        total_z += weight*z
        if withdraw(rule, x, y):
            w += weight
            withdrawn_z += weight*z
    require(n > 0 and 0 <= w <= n, "Invalid trial bin")
    # Every unit has probability w/n of being selected, including repeats.
    mixed = 0 < w < n
    return Counter(strata=1, trials=n, withdrawn=w, sum_z=total_z,
                   mixed_strata=int(mixed), mixed_trials=n*int(mixed),
                   mixed_withdrawals=w*int(mixed), actual=withdrawn_z,
                   matched=Fraction(w*total_z, n))


def summary(counts, opportunities, forced):
    """Positive extra loss means that continuing all admitted trials did better."""
    scale = 200*opportunities
    require(scale > 0 and counts["trials"] <= opportunities, "Invalid opportunity count")
    actual, matched = counts["actual"], counts["matched"]
    return dict(opportunities=opportunities, trials=counts["trials"], withdrawn=counts["withdrawn"],
                strata=counts["strata"], mixed_strata=counts["mixed_strata"],
                mixed_trials=counts["mixed_trials"], mixed_withdrawals=counts["mixed_withdrawals"],
                withdrawn_fraction_of_trials=divide(counts["withdrawn"], counts["trials"]),
                mixed_fraction_of_strata=divide(counts["mixed_strata"], counts["strata"]),
                continue_pp=forced/scale, actual_pp=(forced+actual)/scale,
                matched_pp=float((forced+matched)/scale),
                actual_minus_continue_pp=actual/scale,
                matched_minus_continue_pp=float(matched/scale),
                actual_minus_matched_pp=float((actual-matched)/scale),
                gain_per_withdrawal_pp=divide(-actual, 200*counts["withdrawn"]))


def change(first, last, opportunities):
    """Decompose G1 minus G5 loss. The forced-continuation term cancels."""
    total = first["actual"]-last["actual"]
    matched = first["matched"]-last["matched"]
    allocation = (first["actual"]-first["matched"])-(last["actual"]-last["matched"])
    require(matched+allocation == total, "Gain identity")
    scale = 200*opportunities
    return dict(total_gain_pp=total/scale, matched_gain_pp=float(matched/scale),
                allocation_gain_pp=float(allocation/scale),
                matched_fraction_of_gain=divide(matched, total),
                allocation_fraction_of_gain=divide(allocation, total))


def exposures(rows, folds, signals):
    """Pool the six queries within group and fold, never across group or fold."""
    forced = Counter()
    bins = []
    for index, row in enumerate(rows, 1):
        require(row["topic"] == index and len(row["reviews"]) == 6, "Group identity")
        held = [Counter(), Counter()]
        for pools in row["reviews"]:
            for cases, observations in zip(held, signals(pools, folds), strict=True):
                cases.update(observations)
        for fold, cases in enumerate(held, 1):
            require(cases.total() == 6*39, "Supplier coverage")
            baseline, groups = trial_set(cases)
            forced[index] += baseline
            for x in sorted(groups):
                bins.append((index, fold, x, groups[x]))
    return forced, bins


def analyse(rows, folds, signals, fitted, archived):
    baseline, bins = exposures(rows, folds, signals)
    n = len(rows)*6*78
    by_group = 200*6*78
    # The exposure table is shared. Only the responses vary by arm, path and
    # checkpoint. Sparse rows omit w=0, for which the withdrawn z sum is zero.
    exposure_rows = [[group, fold, x, obs.total(), sum(z*m for (_, z), m in obs.items())]
                     for group, fold, x, obs in bins]
    actions = []
    max_error = 0.
    reports = {}
    for arm in ARMS:
        totals = []
        generations = []
        for g in GENERATIONS:
            aggregate = Counter()
            for chain in CHAINS:
                realized = baseline.copy()
                for index, (group, fold, x, obs) in enumerate(bins):
                    # Test folds use one-based supplier IDs. Fitted records
                    # use zero-based calibration IDs from the opposite half.
                    rule = fitted[2-fold]["fits"][f"{chain}-{arm}"][g]["rule"]
                    values = stratum(rule, x, obs)
                    aggregate.update(values)
                    realized[group] += values["actual"]
                    if values["withdrawn"]:
                        actions.append([index, arm, g, chain, values["withdrawn"], values["actual"]])
                for method, costs in ((arm, realized), ("continue", baseline)):
                    stored = archived["losses"][method][str(chain)][g]
                    require(len(stored) == len(rows), "Loss dimensions")
                    for group, observed in enumerate(stored, 1):
                        error = abs(costs[group]/by_group-observed)
                        require(error <= 1e-12, "Archived group loss mismatch")
                        max_error = max(max_error, error)
            detail = archived["components"][arm][g]
            require((aggregate["trials"], aggregate["withdrawn"]) ==
                    (detail["tried"], detail["withdrawn"]), "Action counts mismatch")
            totals.append(aggregate)
            generations.append(dict(generation=g, **summary(aggregate, 6*n, 6*baseline.total())))
        reports[arm] = dict(generations=generations, g1_to_g5=change(totals[1], totals[5], 6*n))
    return dict(groups=len(rows), max_archive_error_pp=max_error,
                exposure_rows=exposure_rows, withdrawal_rows=actions, arms=reports)


def report():
    sys.path.insert(0, str(ROOT))
    from scripts.evidence_lab import check_review_transfer as audit

    hashes = {}

    def pin(path):
        data = path.read_bytes().replace(b"\r\n", b"\n")
        hashes[path.relative_to(ROOT).as_posix()] = sha256(data).hexdigest()
        return data

    pin(HERE)
    pin(Path(audit.__file__).resolve())
    donors = json.loads(pin(STUDY.parent/"generator-inheritance"/"decisions.json"))
    panel, fitted, results = [json.loads(pin(STUDY/name)) for name in
                              ("panel.json", "fits.json", "results.json")]
    folds = audit._bank(donors["histories"])
    panels = {ep: analyse(panel[ep]["rows"], folds, audit._signals, fitted, results[ep])
              for ep in ("expert", "index09")}
    return dict(
        scope="Post hoc, conditional on observed withdrawal counts. No new model calls or calibration.",
        units="Percentage points per offer. Every generation includes all offers across the six paths.",
        strata="Endpoint, arm, generation, path, group, held-out supplier fold and exact admitted x.",
        exposure_columns=["group", "test_fold", "x", "trial_count", "sum_z"],
        withdrawal_columns=["exposure_index_zero_based", "arm", "generation", "path",
                            "withdrawal_count", "withdrawn_sum_z"],
        indexing="Test fold 1 covers suppliers 1-3 and fold 2 covers 4-6. Missing withdrawal rows mean zero.",
        matching="Withdraw w of n trials uniformly without replacement. Expected extra loss numerator is w*sum_z/n.",
        contrast="G1 loss minus G5 loss. Allocation gain is the change in excess loss over matched withdrawal.",
        interpretation="A matched fraction is signed, not a causal share. Undefined ratios have null values.",
        inputs_sha256_lf=hashes, panels=panels)


def self_test():
    rule = dict(carry=0, cut=0, regions=[])
    cases = Counter({(1, 2, -5): 2, (1, 0, 2): 1, (2, -1, 4): 2, (0, 6, 8): 3})
    forced, groups = trial_set(cases)
    require(forced == 54 and set(groups) == {1, 2}, "Refusal or trial cost")
    first = stratum(rule, 1, groups[1])
    second = stratum(rule, 2, groups[2])
    require(first["withdrawn"] == 1 and first["actual"] == 2
            and first["matched"] == Fraction(-8, 3), "Multiplicity and threshold tie")
    require(second["withdrawn"] == 2 and second["actual"] == second["matched"] == 8,
            "All withdrawn")
    both = first.copy()
    both.update(second)
    require(both["matched"] == Fraction(16, 3) and both["mixed_trials"] == 3,
            "Separate x strata")
    require(summary(both, 8, forced)["actual_pp"] == .04, "All-offer denominator")
    no_withdrawal = stratum(dict(rule, cut=-10), 1, groups[1])
    require(no_withdrawal["matched"] == no_withdrawal["actual"] == 0, "No withdrawals")
    missing = summary(Counter(), 8, forced)
    require(missing["gain_per_withdrawal_pp"]["value"] is None
            and missing["withdrawn_fraction_of_trials"]["status"] == "undefined_zero_denominator",
            "Empty support")
    same = change(first, first, 3)
    require(same["matched_fraction_of_gain"]["value"] is None, "Zero change")
    contrast = change(first, no_withdrawal, 3)
    require(contrast["total_gain_pp"] == 2/600 and contrast["matched_gain_pp"] == -8/1800
            and contrast["allocation_gain_pp"] == 14/1800, "Signed decomposition")
    region = dict(carry=50, cut=0, regions=[[1, 2, 1, 3, 1], [2, 3, 2, 4, 1]])
    require(withdraw(region, 2, 2) and not withdraw(region, 3, 3), "Overlapping regions")
    return dict(self_test="passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    output = self_test() if parser.parse_args().self_test else report()
    encoded = json.dumps(output, ensure_ascii=True, allow_nan=False, sort_keys=True, separators=(",", ":"))
    sys.stdout.buffer.write(encoded.encode("ascii")+b"\n")
