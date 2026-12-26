"""Independent stdlib audit of the paired external generator transfer.

Uses only the archived numerical panel and two rule histories to rebuild all
four tables. The training and inference ledgers are checked separately. This
module imports only independent verifiers, never the production scorer.
"""
from __future__ import annotations

import argparse
from collections import Counter
from fractions import Fraction
from itertools import permutations
import json
from math import atan, pi, sin, sqrt
from pathlib import Path

from . import check_trial_intervals as intervals
from . import check_trial_learning as points
from . import check_trial_ledger as ledger


ROOT = Path(__file__).resolve().parents[2]
STUDY = "docs/rsi/generator-inheritance"
ARMS = ("active", "frozen", "state", "empirical", "zero")
METRICS = ("primary", "direct", "adaptation", "unadapted")
ZERO = points.ZERO
CHAINS = points.CHAINS
check = points.check


def bank(paths):
    """Check prior path continuity and recover all offers, without donor exclusions."""
    _, _, failures = points.histories(paths)
    physical = {}
    for c in CHAINS:
        for g in range(5):
            for arm in (("record",) if g == 0 else points.MODELS):
                row = paths[f"{c}-{arm}"][g]
                key = row["slot"]
                check(key not in physical, "Duplicate donor slot")
                before = points.rule_key(row["before"])
                proposed = before if row["error"] else points.rule_key(row["proposal"])
                physical[key] = (before, proposed)
    check(len(physical) == 78, "Incomplete donor bank")
    return list(physical.values()), failures


def search(program):
    """Return the ordered candidates. All windows see the same single calibration block."""
    if program is None:
        return (ZERO,)
    check(type(program) is dict and set(program) == {"seed", "axis", "window"}, "Generator fields")
    gate, carry, cuts = points.rule_key(program["seed"])
    axis, window = program["axis"], program["window"]
    check(type(window) is int and 1 <= window <= 4 and type(axis) is list and len(axis) == 11
          and all(type(x) is int and abs(x) <= 10000 for x in axis) and abs(axis[1]) <= 100
          and any(axis), "Generator bounds")
    choices = []
    for step in (0, -1, 1, -2, 2):
        p = [x+step*offset for x, offset in zip((gate, carry, *cuts), axis, strict=True)]
        bounded = [max(-10001, min(10000, x)) for x in p]
        choices.append((bounded[0], max(0, min(100, p[1])), tuple(bounded[2:])))
    return tuple(choices)


def checkpoints(histories):
    expected = {f"{c}-{arm}" for c in CHAINS for arm in ARMS[:-1]}
    check(set(histories) == expected, "History coverage")
    states = {}
    for c in CHAINS:
        for arm in ARMS:
            label = f"{c}-{arm}"
            entries = histories.get(label)
            if arm != "zero":
                check(type(entries) is list and len(entries) == 5, "Expected five updates")
            for g in range(6):
                retained, after = None, ZERO
                if g and arm != "zero":
                    event = entries[g-1]
                    after = points.rule_key(event["after"])
                    if arm == "empirical":
                        check(event.get("retained") is None, "Unexpected empirical generator")
                    else:
                        retained = event["retained"]
                # Empirical is recalibrated at G0 as well as at later checkpoints.
                options = None if arm == "empirical" else search(retained)
                states[label, g] = options, after
    return states


def validate(rows):
    check(type(rows) is list and len(rows) >= 60, "Expected at least 30 adjacent pairs")
    for i, row in enumerate(rows, 1):
        check(type(row["topic"]) is int and row["topic"] == i, "Group order")
        reviews = row["reviews"]
        check(type(reviews) is list and len(reviews) == 6, "Six reviews per group")
        for review in reviews:
            check(type(review) is list and len(review) == 9, "Nine pools per review")
            for pool in review:
                check(type(pool) is list and len(pool) == 16
                      and all(type(v) is int and 0 <= v <= 10000 for v in pool), "Invalid pool scores")


def rankings(reviews):
    """Unoriented method gains. Each column contributes six permutations."""
    return [(a[i]-a[0], b[i]-b[0], c[i]-c[0])
            for review in reviews for (a, b, c) in zip(review[::3], review[1::3], review[2::3], strict=True)
            for i in range(1, 16)]


def calibrate(reviews, states):
    ranks = rankings(reviews)
    check(len(ranks) == 270, "Calibration coverage")
    histogram = Counter(case for triple in ranks for case in permutations(triple))
    fitted = points.rule_key(ledger.empirical([histogram]))
    rules = {r for choices, _ in states.values() if choices for r in choices}
    totals = points.loss_totals(ranks, rules)
    # min returns the first candidate among ties, including clipped duplicates.
    return {k: fitted if choices is None else min(choices, key=totals.__getitem__)
            for k, (choices, _) in states.items()}


def direction(calibration, test, states, donors):
    selected = calibrate(calibration, states)
    check(len(donors) == 78, "Expected 78 donors")
    judges = set(selected.values())
    seeds = {k: options[0] if options else ZERO for k, (options, _) in states.items()}
    direct_rules = judges | set(seeds.values()) | {after for _, after in states.values()}
    direct = points.loss_totals(rankings(test), direct_rules)
    # Keep failures and duplicate offers in the denominators. A donor is
    # evaluated on each review separately before forming its three signals.
    donor_rules = {r for offer in donors for r in offer}
    changes = []
    for review in test:
        periods = [points.period(review[j:j+3], donor_rules) for j in (0, 3, 6)]
        changes.extend(points.gains(periods, donors))
    check(len(changes) == 6*78, "Incomplete replacement opportunities")
    primary = points.loss_totals(changes, judges)
    output = {}
    for key, rule in selected.items():
        seed, after = seeds[key], states[key][1]
        output[key] = (primary[rule], direct[rule], direct[seed]-direct[rule], direct[after])
    return output


def reconstruct(rows, states, donors):
    validate(rows)
    tables = {m: {f"{c}-{arm}": [[] for _ in range(6)] for c in CHAINS for arm in ARMS} for m in METRICS}
    for j in range(1, len(rows), 2):
        a, b = rows[j-1]["reviews"], rows[j]["reviews"]
        forward = direction(a, b, states, donors)
        reverse = direction(b, a, states, donors)
        for tag, g in states:
            for i, metric in enumerate(METRICS):
                count = 6*78*6 if metric == "primary" else 6*3*15*6
                combined = forward[tag, g][i]+reverse[tag, g][i]
                tables[metric][tag][g].append(combined/(2*200*count))
    return tables


def critical_t():
    """Integrate the t(5) density after substituting t=sqrt(5)*tan(u)."""
    lower, upper = 0., 10.
    for _ in range(64):
        t = (lower+upper)/2
        u = atan(t/sqrt(5))
        cdf = .5+(u+2*sin(2*u)/3+sin(4*u)/12)/pi
        if cdf < 1-.05/24:
            lower = t
        else:
            upper = t
    return (lower+upper)/2


def contrasts(tables):
    """Contrast aligned cells before computing the chain and pair margins."""
    grid = {}
    for c in CHAINS:
        def cell(metric, arm, generation, pair):
            return Fraction(tables[metric][f"{c}-{arm}"][generation][pair])

        contrasts_by_pair = {}
        for j in range(len(tables["primary"][f"{c}-active"][0])):
            effects = {}
            for method in ("primary", "direct"):
                active = cell(method, "active", 5, j)
                for other in ARMS[1:]:
                    effects[method+"_"+other] = cell(method, other, 5, j)-active
            effects["direct_g1"] = cell("direct", "active", 1, j)-cell("direct", "active", 5, j)
            change = {arm: cell("adaptation", arm, 5, j)-cell("adaptation", arm, 1, j)
                      for arm in ("active", "frozen", "state")}
            for control in ("frozen", "state"):
                effects["adaptation_"+control] = change["active"]-change[control]
            effects["adaptation_g1"] = change["active"]
            for name, effect in effects.items():
                contrasts_by_pair.setdefault(name, []).append(float(effect))
        for name, row in contrasts_by_pair.items():
            grid.setdefault(name, []).append(row)
    check(len(grid) == 12, "Twelve contrasts required")
    threshold = critical_t()
    result = {}
    for name, matrix in grid.items():
        estimated = intervals.estimate(matrix, threshold)
        result[name] = {k: estimated[k] for k in ("pp", "adjusted")}
    return result


def verify(root=ROOT):
    root = Path(root).resolve()
    base = root/STUDY
    panel, panel_hash = points.load(base/"panel.json")
    decisions, decisions_hash = points.load(base/"decisions.json")
    previous, donor_hash = points.load(root/points.STUDY/"decisions.json")
    donors, failures = bank(previous["histories"])
    states = checkpoints(decisions["histories"])
    rows = panel["rows"]
    tables = reconstruct(rows, states, donors)
    expected = contrasts(tables)
    results, results_hash = points.load(base/"results.json")
    reported = {k: {field: row[field] for field in ("pp", "adjusted")}
                for k, row in results["statistics"]["contrasts"].items()}
    discrepancy = max(points.compare(tables, results["tables"], "tables"),
                      points.compare(expected, reported, "contrasts"))
    n = len(rows)//2
    return dict(panel_sha256=panel_hash, decisions_sha256=decisions_hash, donors_sha256=donor_hash,
                results_sha256=results_hash, pairs=n, directions=2*n, unpaired_groups=len(rows) % 2,
                donor_slots=len(donors), failed_donor_slots=failures, verified_cells=len(states)*len(tables)*n,
                verified_intervals=len(expected), critical_t=critical_t(), contrasts=expected,
                max_abs_error=discrepancy)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help="Repository or offline archive root")
    print(json.dumps(verify(parser.parse_args().root), sort_keys=True, indent=2))
