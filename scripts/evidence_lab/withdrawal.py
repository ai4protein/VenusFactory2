"""Score provisional use and withdrawal of literature decision rules on held-out topics."""
from __future__ import annotations

import argparse
from collections import Counter
from fractions import Fraction
from itertools import permutations
from math import isclose
from pathlib import Path
from statistics import fmean

from scripts.evidence_lab import memory_challenge as history, run_memory as run, score_memory

BASE = run.BASE.parent/"withdrawal-study"
dm = run.dm
# t(5), two-sided simultaneous 95% coverage for four contrasts.
CRITICAL = 3.8100046998446433
RATINGS = ("graded", "strict")


def pooled(raw, design):
    """Release only aggregate top-ten scores. Publication-level judgments remain local."""
    weights = [design["anchor"], *design["menu"]]
    run.check(len(weights) == 16 and sorted(weights) == sorted(dm.BANK), "Ranking menu")
    scores = []
    for topic in raw["rows"]:
        row = dict(topic=topic["topic"], graded=[], strict=[])
        run.check(len(topic["pools"]) == 9, "Nine pools required")
        for items in topic["pools"]:
            n = len(items)
            run.check(n >= 20 and all(len(v) == 7 and all(type(x) is int for x in v)
                                     and (v[5], v[6]) in ((0, 0), (5000, 0), (10000, 10000))
                                     for v in items), "Invalid positions")
            run.check(all(sorted(v[i] for v in items) == list(range(1, n+1)) for i in range(5)),
                      "Invalid component rank")
            order = [[10**9//(60+x) for x in v[:5]] for v in items]
            per_method = []
            for w in weights:
                def key(j):
                    return sum(a*b for a, b in zip(order[j], w, strict=True))
                per_method.append(sorted(range(n), key=key, reverse=True)[:10])
            for i, label in enumerate(RATINGS, 5):
                row[label].append([round(Fraction(sum(items[j][i] for j in top), 10))
                                   for top in per_method])
        scores.append(row)
    return dict(meta=raw["meta"], rows=scores)


def periods(scores, changes):
    """Three disjoint sets of papers. Six within-period orientations per comparison."""
    run.check(len(scores) == 9 and all(len(row) == 16 and all(type(x) is int and 0 <= x <= 10000
                                                             for x in row) for row in scores),
              "Expect nine by sixteen scores")
    gains = [[x-row[0] for x in row[1:]] for row in scores]
    result = []
    for start in (0, 3, 6):
        panel = [list(zip(*order, strict=True)) for order in permutations(gains[start:start+3])]
        result.append(history.triple_gains(changes, panel))
    return result


def trial(rule, x):
    """Choose which version incurs the first cost using only the initial screen."""
    if isinstance(rule, str):
        run.check(rule in ("keep", "replace"), "Unrecognized control")
        return rule == "replace"
    return x > rule["gate"]


def retain(rule, x, y):
    """No access to the terminal outcome. An initial rejection precludes a switch."""
    if isinstance(rule, str):
        return rule == "replace"
    return dm.gate.act(rule, x, y) == "accept"


def costs(rule, opportunities):
    counts = Counter()
    losses = Counter()
    total = terminal = benefit = fixed = 0
    for x, y, z in opportunities:
        use = trial(rule, x)
        first = max(y, 0) - use*y
        keep = retain(rule, x, y)
        run.check(keep <= use, "Changed a rejected rule")
        last = max(z, 0) - keep*z
        counts["provisional" if use else "reject"] += 1
        if use:
            counts["continue" if keep else "withdraw"] += 1
        if first:
            key = "trial_harm" if use else "reject_trial"
            counts[key] += 1
            losses[key] += first
        if last:
            key = "reject_final" if not use else ("continue_harm" if keep else "withdraw_harm")
            counts[key] += 1
            losses[key] += last
        if use and not keep and z < 0:
            counts["withdraw_help"] += 1
        benefit += (keep-use)*z
        total += first+last
        terminal += last
        fixed += first+max(z, 0)-use*z
    n = len(opportunities)
    run.check(n and total == sum(losses.values()) == fixed-benefit, "Costs do not reconcile")
    return dict(loss_pp=total/(200*n), final_pp=terminal/(100*n),
                withdraw_pp=benefit/(200*n), no_withdraw_pp=fixed/(200*n),
                counts=dict(counts), losses_bp=dict(losses))


def describe(panels, arm, g):
    rows = [v for c in run.CHAINS for v in panels[f"{c}-{arm}"][g]]
    def sums(field):
        return dict(sum((Counter(row[field]) for row in rows), Counter()))
    stats = {k: fmean(v[k] for v in rows) for k in ("loss_pp", "withdraw_pp", "no_withdraw_pp", "final_pp")}
    run.check(isclose(stats["loss_pp"]+stats["withdraw_pp"], stats["no_withdraw_pp"], abs_tol=1e-12),
              "Net value of withdrawal")
    return dict(**stats, counts=sums("counts"), losses_bp=sums("losses_bp"))


def contrasts(panels):
    result = {}
    for control in ("replay", "state"):
        end, accel = [], []
        for c in run.CHAINS:
            rows = [panels[f"{c}-{arm}"] for arm in ("record", control)]
            paired = [[b["loss_pp"]-a["loss_pp"] for a, b in zip(left, right, strict=True)]
                      for left, right in zip(*rows, strict=True)]
            end.append(paired[5])
            accel.append([a-2*b+d for a, b, d in zip(paired[1], paired[3], paired[5], strict=True)])
        for key, values in (("end", end), ("accel", accel)):
            stats = score_memory._estimate(values)
            stats["adjusted"] = [stats["pp"]+s*CRITICAL*stats["se"] for s in (-1, 1)]
            result[key+"_"+control] = stats
    return result


def cases(three, ids):
    return [(a[j], b[j], c[j]) for a, b, c in permutations(three) for j in ids]


def loss_sensitivity(panels, gains, rules, ids):
    """Reuse computed costs by slot. Each slot has six assignments."""
    vals = {}
    for key, path in rules.items():
        vals[key] = []
        for g, rule in enumerate(path):
            key_rule = history._key(rule)
            rows = []
            for i, matrix in enumerate(gains):
                values = panels[key_rule, i]
                rows.append({"loss_pp": fmean(values[j] for j in ids)})
            vals[key].append(rows)
    return {k: v["pp"] for k, v in contrasts(vals).items()}


def analyse(rows, changes, rules, rating):
    topics = [r["topic"] for r in rows]
    run.check(len(set(topics)) == len(topics) >= 2 and all(type(i) is int and 110 <= i < 140 for i in topics),
              "Duplicate, missing or ineligible topics")
    run.check(len(changes) == 18 and all(not r["error"] for r in changes), "Historical proposals")
    gains = [periods(r[rating], changes) for r in rows]
    all_slots = list(range(18))
    support = [history.signs([x for row in triple for x in row]) for triple in gains]
    positive = sum(r["beneficial"] > 0 for r in support)
    negative = sum(r["harmful"] > 0 for r in support)
    cache, per_slot = {}, {}

    def evaluate(rule):
        key = rule if isinstance(rule, str) else history._key(rule)
        if key not in cache:
            cache[key] = [costs(rule, cases(t, all_slots)) for t in gains]
            if not isinstance(rule, str):
                for i, triple in enumerate(gains):
                    values = [costs(rule, cases(triple, [j]))["loss_pp"] for j in all_slots]
                    run.check(isclose(fmean(values), cache[key][i]["loss_pp"], abs_tol=1e-12),
                              "Slot contribution")
                    per_slot[key, i] = values
        return cache[key]

    panels = {key: [evaluate(rule) for rule in path] for key, path in rules.items()}
    summary = {arm: [describe(panels, arm, g) for g in range(6)] for arm in dm.ALL}
    controls = {name: fmean(v["loss_pp"] for v in evaluate(name)) for name in ("keep", "replace")}
    controls["average"] = summary["record"][0]["loss_pp"]
    unique, dropped = {}, {}
    for j, change in enumerate(changes):
        proposal = history._key(change["proposal"])
        unique.setdefault(proposal, []).append(j)
    for group in unique.values():
        ids = [j for j in all_slots if j not in group]
        dropped[changes[group[0]]["slot"]] = loss_sensitivity(per_slot, gains, rules, ids)
    retained = [group[0] for group in unique.values()]
    distinct = {}
    for j, change in enumerate(changes):
        pair = (history._key(change["before"]), history._key(change["proposal"]))
        distinct.setdefault(pair, j)
    return dict(topics=topics, gains=gains, panels=panels, summary=summary, controls=controls,
                contrasts=contrasts(panels), support=dict(by_topic=support, positive=positive, negative=negative,
                sufficient=len(topics) >= 20 and min(positive, negative) >= 10),
                unique_proposals=retained, collapsed=loss_sensitivity(per_slot, gains, rules, retained),
                unique_changes=list(distinct.values()),
                collapsed_changes=loss_sensitivity(per_slot, gains, rules, list(distinct.values())),
                delete_proposal=dropped)


def evaluate(base=BASE, *, write=False):
    original = base.parent/"decision-memory"
    frozen = run.read(base/"frozen.json")
    required = {p.relative_to(run.runner.ROOT).as_posix() for p in (
        base/"PROTOCOL.md", base/"sources.md", base/"inventory.json", Path(__file__),
        original/"decisions.json", original/"locked.json", original/"forks/locked.json")}
    run.check(required <= frozen.keys(), "Incomplete decision freeze")
    for name, digest in frozen.items():
        path = run.runner.ROOT/name
        run.check(path.resolve() == path.absolute() and path.resolve().is_relative_to(run.runner.ROOT)
                  and run.inputs(path) == digest, "Changed input "+name)
    paths, _ = run.collect(original)
    changes = history.history(base.parent/"attribution-study")
    rules = {f"{c}-{a}": [dm.START]+[r["after"]["rule"] for r in paths[c, a]]
             for c in run.CHAINS for a in dm.ALL}
    data = run.read(base/"panel.json")
    run.check(data["meta"] == run.read(base/"inventory.json"), "Different topic eligibility")
    hashes = {p.name: run.inputs(p) for p in (base/"PROTOCOL.md", base/"panel.json",
              original/"decisions.json", original/"locked.json", Path(__file__))}
    results = {label: analyse(data["rows"], changes, rules, label) for label in RATINGS}
    results["sha256"] = hashes
    run.verify(base/"results.json", results, create=write)
    print("Verified trial and withdrawal decisions on", len(data["rows"]), "topics")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    evaluate(write=cli.parse_args().write)
