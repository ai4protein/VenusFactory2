"""Reconstruct the index-transfer losses and intervals from numerical archives.

Only independent audit modules are dependencies. This check starts from the
archived retrieval scores and policy histories. It neither verifies original
indexing nor treats directions within a pair as independent observations.
"""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass
from itertools import permutations
import json
from pathlib import Path

from . import check_inheritance_transfer as inherited
from . import check_trial_intervals as intervals
from . import check_trial_learning as points
from . import check_trial_ledger as ledger


ROOT = Path(__file__).resolve().parents[2]
STUDY = "docs/rsi/index-transfer"
SUPPLIERS = ((1, 2, 3), (4, 5, 6))
CHAIN = range(1, 7)
GEN = range(6)
LEARNED = ("active", "state", "frozen", "empirical")
METHODS = tuple(a+"_"+b for b in ("meta", "direct") for a in LEARNED) + (
    "zero", "trial_all", "keep", "active_no_withdraw")
COMPARISONS = ("active_direct", "empirical_meta", "zero", "trial_all",
               "active_no_withdraw", "frozen_meta", "state_meta", "active_g1")
OPPORTUNITIES = 1404
check = points.check


def suppliers(paths):
    """Retain each physical call once, including no-ops and unsuccessful calls."""
    _, _, failures = points.histories(paths)
    folds = []
    for chains in SUPPLIERS:
        changes = []
        for c in chains:
            events = [paths[f"{c}-record"][0]]
            for arm in points.MODELS:
                events.extend(paths[f"{c}-{arm}"][1:])
            check(len({e["slot"] for e in events}) == 13, "Missing donor positions")
            for e in events:
                parent = points.rule_key(e["before"])
                proposal = parent if e["error"] else points.rule_key(e["proposal"])
                changes.append((parent, proposal))
        check(len(changes) == 39, "Supplier split")
        folds.append(tuple(changes))
    return tuple(folds), failures


@dataclass(frozen=True)
class Block:
    topic: int
    direct: tuple
    offers: tuple


def block(row, donors):
    """Keep unoriented triples until a loss or empirical fit needs all six roles."""
    check(len(donors) == 2 and all(len(x) == 39 for x in donors), "Supplier split")
    rules = {r for fold in donors for change in fold for r in change}
    direct, offers = [], ([], [])
    for query in row["reviews"]:
        periods = []
        for pools in zip(query[::3], query[1::3], query[2::3], strict=True):
            # Column 0 is the common reference, never its own challenger.
            differences = [[x-pool[0] for x in pool[1:14]] for pool in pools]
            direct.extend(zip(*differences, strict=True))
            # The inner substitution experiment uses *all* fifteen challengers.
            periods.append(points.period(pools, rules))
        for fold, bank in enumerate(donors):
            offers[fold].extend(points.gains(periods, bank))
    for triples in (direct, *offers):
        check(len(triples)*6 == OPPORTUNITIES, "Unequal decision counts")
    return Block(row["topic"], tuple(direct), tuple(map(tuple, offers)))


def sign_support(group):
    # Each of the three entries serves twice as the final signal.
    signals = [z for offers in group.offers for triple in offers for z in triple]
    positive = 2*sum(x > 0 for x in signals)
    negative = 2*sum(x < 0 for x in signals)
    return dict(topic=group.topic, positive=positive > 0, negative=negative > 0,
                both=min(positive, negative) > 0, all_tie=positive+negative == 0,
                positive_count=positive, negative_count=negative, zero_count=2*signals.count(0))


def fit(triples, choices):
    """Select within each checkpoint in a single group and one training type."""
    cases = Counter(p for t in triples for p in permutations(t))
    check(sum(cases.values()) == OPPORTUNITIES, "Unequal training block")
    empirical = points.rule_key(ledger.empirical([cases]))
    costs = points.loss_totals(triples, {r for options in choices.values() if options for r in options})
    return {key: empirical if options is None else min(options, key=costs.__getitem__)
            for key, options in choices.items()}


def select(group, fold, choices):
    """Freeze every judge before the held-out group enters the calculation."""
    fitted = {"meta": fit(group.offers[fold], choices), "direct": fit(group.direct, choices)}
    selected = {}
    for c in CHAIN:
        for g in GEN:
            for arm in LEARNED:
                for level, table in fitted.items():
                    selected[arm+"_"+level, c, g] = table[f"{c}-{arm}", g]
            gate, carry, _ = selected["active_meta", c, g]
            selected["active_no_withdraw", c, g] = (gate, carry, (-10001,)*9)
            for name, rule in points.FIXED.items():
                selected[name, c, g] = rule
    return selected


def pair(first, second, choices):
    check(first.topic % 2 == 1 and second.topic == first.topic+1, "Incorrect pair")
    totals = Counter()
    for train, test in ((first, second), (second, first)):
        for fit_fold, evaluation_fold in ((0, 1), (1, 0)):
            selected = select(train, fit_fold, choices)
            held_out = test.offers[evaluation_fold]
            check(6*len(held_out) == OPPORTUNITIES, "Unequal test block")
            losses = points.loss_totals(held_out, set(selected.values()))
            for key, rule in selected.items():
                totals[key] += losses[rule]
    # Four equally weighted assignments, two decisions in each numerator.
    return {key: value/(4*2*100*OPPORTUNITIES) for key, value in totals.items()}


def reconstruct(rows, states, donors):
    inherited.validate(rows)
    choices = {k: decisions for k, (decisions, _) in states.items()}
    tables = {m: {str(c): [[] for _ in GEN] for c in CHAIN} for m in METHODS}
    signs = []
    for i in range(1, len(rows), 2):
        left, right = (block(rows[j], donors) for j in (i-1, i))
        signs.extend([sign_support(left), sign_support(right)])
        values = pair(left, right, choices)
        for method in METHODS:
            for c in CHAIN:
                for g in GEN:
                    tables[method][str(c)][g].append(values[method, c, g])
    support = dict(groups=len(signs), pairs=len(signs)//2, omitted=len(rows) % 2, by_group=signs)
    for name in ("positive", "negative", "both", "all_tie"):
        support[name] = sum(item[name] for item in signs)
    return tables, support


def contrasts(tables):
    threshold = intervals.critical_t()
    out = {}
    for label in COMPARISONS:
        method, step = ("active_meta", 1) if label == "active_g1" else (label, 5)
        differences = []
        for c in map(str, CHAIN):
            control, final = tables[method][c][step], tables["active_meta"][c][5]
            differences.append([x-y for x, y in zip(control, final, strict=True)])
        estimate = intervals.estimate(differences, threshold)
        out[label] = {k: estimate[k] for k in ("pp", "adjusted")}
    return out


def verify(root=ROOT):
    root = Path(root).resolve()
    panel, panel_hash = points.load(root/STUDY/"panel.json")
    population, states_hash = points.load(root/inherited.STUDY/"decisions.json")
    previous, donor_hash = points.load(root/points.STUDY/"decisions.json")
    donors, failures = suppliers(previous["histories"])
    states = inherited.checkpoints(population["histories"])
    check(len(panel["rows"]) == len(panel["strict"]), "Endpoint length")
    results, results_hash = points.load(root/STUDY/"results.json")
    check(set(results) == {"rows", "strict"}, "Endpoint keys")
    n = len(panel["rows"])//2
    discrepancy, estimates, support = 0., {}, {}
    for field in ("rows", "strict"):
        rebuilt, signs = reconstruct(panel[field], states, donors)
        support[field] = {k: v for k, v in signs.items() if k != "by_group"}
        estimates[field] = contrasts(rebuilt)
        record = results[field]
        actual = {k: {name: v[name] for name in ("pp", "adjusted")}
                  for k, v in record["statistics"]["contrasts"].items()}
        discrepancy = max(discrepancy,
                          points.compare(rebuilt, record["losses"], field+".losses"),
                          points.compare(estimates[field], actual, field+".contrasts"))
        if "support" in record:
            intervals.compare(signs, record["support"], field+".support")
        if "adequate_support" in record["statistics"]:
            adequate = min(signs["positive"], signs["negative"]) >= 10
            check(record["statistics"]["adequate_support"] is adequate, field+".adequate_support")
        if "details" in record:
            details = record["details"]
            intervals.compare(list(map(list, SUPPLIERS)), details["donor_folds"], field+".donor_folds")
            intervals.compare(OPPORTUNITIES, details["opportunities_per_direction"], field+".opportunities")
            for kind in ("direct", "meta"):
                intervals.compare(4*n*OPPORTUNITIES, details["training"][kind]["opportunities"],
                                  field+"."+kind+".opportunities")
    return dict(panel_sha256=panel_hash, decisions_sha256=states_hash, donors_sha256=donor_hash,
                results_sha256=results_hash, pairs=n, directions_per_endpoint=4*n,
                unpaired_groups=len(panel["rows"]) % 2, donor_slots=sum(map(len, donors)),
                failed_donor_slots=failures, opportunities_per_direction=OPPORTUNITIES,
                verified_cells=2*len(METHODS)*len(CHAIN)*len(GEN)*n,
                verified_intervals=2*len(COMPARISONS), critical_t=intervals.critical_t(),
                support=support, contrasts=estimates, max_abs_error=discrepancy)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    print(json.dumps(verify(parser.parse_args().root), sort_keys=True, indent=2))
