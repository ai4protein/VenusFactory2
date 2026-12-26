"""Evaluate inherited literature decision rules on fixed, ordered pools."""
from __future__ import annotations

from collections import Counter
from fractions import Fraction
from math import fsum

from scripts.evidence_lab import check_passage_policy as audit
from scripts.evidence_lab import withdrawal_value as review

ix = review.ix
C = range(1, 7)
G = range(6)
ARMS = ("active", "frozen", "state", "empirical")
FIELDS = ("mm", "continue", "x", "xy", "permit", "all")
CONTROLS = {"g1": ("active", "xy", 1), "frozen": ("frozen", "xy", 5),
            "state": ("state", "xy", 5), "continue": ("active", "continue", 5),
            "initial": ("active", "x", 5), "original": ("active", "mm", 5),
            "unconditional": ("active", "all", 5), "empirical": ("empirical", "xy", 5)}


def ordered(pools, rules, offers):
    """Three ordered triples, fifteen comparisons each, one direction only."""
    if len(pools) != 9 or any(len(p) != 16 or any(type(v) is not int or not 0 <= v <= 10000
                                                  for v in p) for p in pools):
        raise ValueError("Expected nine pools and sixteen rankers")
    losses = {}
    for key, rule in rules.items():
        vector = []
        for start in (0, 3, 6):
            triples = Counter(tuple(p[j]-p[0] for p in pools[start:start+3]) for j in range(1, 16))
            vector.append(audit.assess(rule, None, (None, None, False), triples)["mm"])
        losses[key] = vector
    by_fold = []
    for suppliers in ix.FOLDS:
        observations = Counter()
        for c in suppliers:
            for (parent, child), n in offers[c].items():
                gains = tuple(round(Fraction(x-y, 30)) for x, y in
                              zip(losses[parent], losses[child], strict=True))
                observations[gains] += n
        if observations.total() != 39:
            raise ValueError("All 39 offers must be present")
        by_fold.append(observations)
    return by_fold


def costs(rule, cutoff, cases):
    """Conserve the entire denominator, even for failed or identical offers."""
    out = Counter()
    for (x, y, z), n in cases.items():
        b = x > rule["gate"]
        c = b and (cutoff is None or x+y > cutoff)
        out["tried"] += n*b
        out["withdrawn"] += n*(b-c)
        out["reject_trial"] += n*(1-b)*max(0, y)
        out["reject_final"] += n*(1-b)*max(0, z)
        out["trial_harm"] += n*b*max(0, -y)
        out["false_accept"] += n*c*max(0, -z)
        out["false_rollback"] += n*(b-c)*max(0, z)
    return out


def calibration(rows, donor_paths, compiled):
    programs, _, targets = compiled
    rules, _, suppliers = donor_paths
    blocks = [Counter(), Counter()]
    for row in rows:
        for block, sample in zip(blocks, ordered(row["pools"], rules, suppliers), strict=True):
            block.update(sample)
    fitted = []
    for block in blocks:
        selected = ix._fit(programs, block)
        cache = {}
        records = {}
        for arm in ARMS:
            for c in C:
                for g in G:
                    rule = selected[targets[f"{c}-{arm}", g][0]]
                    key = ix.trial._rule(rule)
                    if key not in cache:
                        cutoffs = review.fit(rule, block)
                        if cutoffs != audit.fit(rule, block):
                            raise ValueError("Exhaustive calibration disagrees")
                        cache[key] = cutoffs
                    records[f"{arm}-{c}-{g}"] = dict(rule=rule, fitted=list(cache[key]))
        fitted.append(records)
    return fitted


def describe(table, n):
    def series(arm, name):
        return [fsum(v for path in table[arm][name] for v in path[g])/(6*n) for g in G]

    curves = {arm: {key: series(arm, key) for key in FIELDS} for arm in ARMS}
    contrasts = {}
    main = table["active"]["xy"]
    for name, (arm, field, generation) in CONTROLS.items():
        gains = [[a-b for a, b in zip(ref[generation], path[5], strict=True)]
                 for ref, path in zip(table[arm][field], main, strict=True)]
        contrasts[name] = review.study.scoring._estimate(gains)
    paths = [[fsum(values)/n for values in path] for path in main]
    curve = curves["active"]["xy"]
    effect = [a-b for a, b in zip(curves["active"]["continue"], curve, strict=True)]
    return dict(trajectories=curves, contrasts=contrasts, active_paths=paths, review_gain=effect,
                change_in_gain=effect[5]-effect[1], decreasing=all(curve[g] < curve[g-1] for g in range(2, 6)))


def assess(rows, donor_paths, fitted):
    """Training has finished. A proposal from one half faces the other half's fit."""
    matrix = {a: {m: [[[] for _ in G] for _ in C] for m in FIELDS} for a in ARMS}
    effects = [Counter() for _ in G]
    support = []
    rules, _, suppliers = donor_paths
    for row in rows:
        tests = ordered(row["pools"], rules, suppliers)
        terminal = Counter()
        for cases in tests:
            for (_, _, z), n in cases.items():
                terminal["positive" if z > 0 else "negative" if z < 0 else "zero"] += n
        support.append(dict(topic=row["topic"], **terminal))
        cache = {}
        for arm in ARMS:
            for c in C:
                for g in G:
                    pair = Counter()
                    for fold in (0, 1):
                        record = fitted[fold][f"{arm}-{c}-{g}"]
                        rule, limits = record["rule"], tuple(record["fitted"])
                        key = fold, ix.trial._rule(rule), limits
                        if key not in cache:
                            test = tests[1-fold]
                            amounts = audit.assess(rule, None, limits, test)
                            compared, _ = review.assess(rule, rule, limits, test)
                            detail = costs(rule, limits[1], test)
                            if (any(amounts[k] != compared[k] for k in FIELDS)
                                    or sum(detail[k] for k in ix.trial.ERRORS) != amounts["xy"]):
                                raise ValueError("Independent loss calculation disagrees")
                            cache[key] = amounts, detail
                        values, detail = cache[key]
                        pair.update(values)
                        if arm == "active":
                            effects[g].update(detail)
                    for method in FIELDS:
                        matrix[arm][method][c-1][g].append(pair[method]/(200*78))
    n = len(rows)
    denominator = n*6*78
    components = [dict(tried=event["tried"], withdrawn=event["withdrawn"], opportunities=denominator,
                       loss={k: event[k]/(200*denominator) for k in ix.trial.ERRORS}) for event in effects]
    return dict(panels=matrix, support=support, components=components)


def analyse(panel, donor_paths, compiled):
    for name, minimum in (("train", 15), ("test", 25)):
        ids = [r["topic"] for r in panel[name]]
        if len(set(ids)) != len(ids) or len(ids) < minimum or ids != panel["meta"][name]["retained_topics"]:
            raise ValueError("Invalid topic inventory")
    if {r["topic"] for r in panel["train"]} & {r["topic"] for r in panel["test"]}:
        raise ValueError("Shared topic identifier")
    fitted = calibration(panel["train"], donor_paths, compiled)
    result = assess(panel["test"], donor_paths, fitted)
    stats = describe(result["panels"], len(panel["test"]))
    sufficient = all(sum(bool(t.get(sign)) for t in result["support"]) >= 10
                     for sign in ("positive", "negative"))
    bounds = {k: row["adjusted"][0] > 0 for k, row in stats["contrasts"].items()}
    decisions = dict(sufficient=sufficient,
                     history=sufficient and all(bounds[k] for k in ("g1", "frozen", "state")),
                     withdrawal=sufficient and bounds["continue"],
                     sustained=sufficient and all(bounds.values()) and stats["decreasing"]
                     and stats["change_in_gain"] > 0)
    return dict(fitted=fitted, results=result, statistics=stats, decisions=decisions)
