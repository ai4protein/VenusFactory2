"""Offline attribution of withdrawal costs with crossed gates and matched trials.

This post hoc diagnostic never submits requests, proposes new generators or
changes how any production policy acts. Test outcomes cannot enter the fit.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from fractions import Fraction
from math import fsum, isclose
from pathlib import Path

from scripts.evidence_lab import evaluate_index_transfer as study
from scripts.evidence_lab import index_calibration as ix


run = study.run
ROOT = study.BASE.parent
DEST = ROOT / "withdrawal-value"
SOURCES = {"reviews25": ("trial-learning", "rows"),
           "reviews24": ("generator-inheritance", "rows"),
           "broad": ("index-transfer", "rows"),
           "strict": ("index-transfer", "strict")}
# Each pair reports loss(left) - loss(right), positive favoring the right.
CONTRASTS = {
    "review_at_meta_gate": ("md", "mm"),
    "review_at_direct_gate": ("dd", "dm"),
    "value_vs_continue": ("continue", "mm"),
    "value_vs_matched": ("matched", "mm"),
    "learned_permission_vs_original": ("mm", "permit"),
    "xy_vs_x": ("x", "xy"),
    "xy_vs_continue": ("continue", "xy"),
    "xy_vs_use_all": ("all", "xy"),
}


def fit(rule, history):
    """Fit two one-dimensional terminal thresholds and a withdrawal permission.

    Only calibration records that pass the fixed initial gate can inform the
    three interventions. Prefix sums give the exact saved cost of withdrawing
    at or below each distinct signal, relative to continuing all trials.
    """
    values = (Counter(), Counter())
    gain = 0
    if not history or any(type(n) is not int or n <= 0 for n in history.values()):
        raise ValueError("Invalid calibration multiplicity")
    for (x, y, z), n in history.items():
        if x <= rule["gate"]:
            continue
        values[0][x] -= n*z
        values[1][x+y] -= n*z
        if ix.trial.ACT(rule, x, y) != "accept":
            gain -= n*z

    def best(scores):
        # Conservative tie handling. Disable withdrawal on zero training
        # benefit, otherwise withdraw as few trials as possible on ties.
        threshold = None
        value = high = 0
        for key in sorted(scores):
            value += scores[key]
            if value > high:
                high, threshold = value, key
        return threshold

    return best(values[0]), best(values[1]), gain > 0


def conditional_cost(bins):
    """Expected extra loss numerator under exchangeability at fixed x.

    A bin holds trial multiplicity, withdrawal multiplicity and the sum of
    terminal gains on all trials. We condition on the observed withdrawal
    count in every bin. This benchmark cannot be executed sequentially.
    """
    value = Fraction()
    for n, withdrawn, total in bins:
        if not 0 <= withdrawn <= n or n <= 0:
            raise ValueError("Invalid trial count")
        value += Fraction(withdrawn*total, n)
    return value


def assess(meta, direct, fitted, cases):
    """Cross initial gate with terminal rule, never gating the trial twice."""
    if not cases or any(type(n) is not int or n <= 0 for n in cases.values()):
        raise ValueError("Invalid assessment multiplicity")
    cut_x, cut_xy, allowed = fitted
    md, dm = dict(direct, gate=meta["gate"]), dict(meta, gate=direct["gate"])
    costs = Counter({name: 0 for name in ("mm", "md", "dm", "dd", "all", "continue",
                                          "x", "xy", "permit", "matched")})
    counts = Counter({"fits": 1, "allowed": int(allowed)})
    bins = defaultdict(lambda: [0, 0, 0])
    for (x, y, z), n in cases.items():
        b, other = x > meta["gate"], x > direct["gate"]
        m = b and ix.trial.ACT(meta, x, y) == "accept"
        d = other and ix.trial.ACT(direct, x, y) == "accept"
        swapped = b and ix.trial.ACT(md, x, y) == "accept"
        opposite = other and ix.trial.ACT(dm, x, y) == "accept"
        reference = max(y, 0)+max(z, 0)
        base = reference-b*y
        alt = reference-other*y
        costs["mm"] += n*(base-m*z)
        costs["md"] += n*(base-swapped*z)
        costs["dm"] += n*(alt-opposite*z)
        costs["dd"] += n*(alt-d*z)
        costs["all"] += n*(reference-y-z)
        costs["continue"] += n*(base-b*z)
        costs["permit"] += n*(base-(m if allowed else b)*z)
        costs["x"] += n*(base-(b and (cut_x is None or x > cut_x))*z)
        costs["xy"] += n*(base-(b and (cut_xy is None or x+y > cut_xy))*z)
        counts["cases"] += n
        if b:
            counts["tried"] += n
            counts["withdrew"] += n*(not m)
            bucket = bins[x]
            bucket[0] += n
            bucket[1] += n*(not m)
            bucket[2] += n*z
            if m != swapped:
                counts["changed"] += n
                delta = (m-swapped)*z
                counts["tied"] += n*(delta == 0)
                counts["saved"] += n*max(0, delta)
                counts["lost"] += n*max(0, -delta)
    counts["movable"] = sum(n for n, w, _ in bins.values() if 0 < w < n)
    costs["matched"] = costs["continue"]+conditional_cost(bins.values())
    if costs["md"]-costs["mm"] != counts["saved"]-counts["lost"]:
        raise ValueError("Discordance accounting")
    return costs, counts


def summarize(table, counts):
    names = tuple(table)
    means = {k: [fsum(x for path in table[k] for x in path[g])/(6*len(table[k][0][g]))
                 for g in ix.GENERATIONS] for k in names}
    contrasts = {}
    for name, (a, b) in CONTRASTS.items():
        rows = [[x-y for x, y in zip(r[5], s[5], strict=True)]
                for r, s in zip(table[a], table[b], strict=True)]
        contrasts[name] = study.scoring._estimate(rows)
    return dict(means=means, contrasts=contrasts, counts=counts, panels=table)


def evaluate(rows, compiled, donor_paths, original=None):
    ix.trial._validate(rows)
    programs, _, selected = compiled
    rules, _, sources = donor_paths
    pairs = len(rows)//2
    run.check(pairs >= 30, "Too few pairs")
    counts = [Counter() for _ in ix.GENERATIONS]
    table = {}
    for i in range(pairs):
        groups = [ix._group(row["reviews"], rules, sources) for row in rows[2*i:2*i+2]]
        accum = [[Counter() for _ in ix.GENERATIONS] for _ in ix.CHAINS]
        for j, (rankings, train) in enumerate(groups):
            direct = ix._fit(programs, rankings)
            for fold in (0, 1):
                history, test = train[fold], groups[1-j][1][1-fold]
                meta = ix._fit(programs, history)
                # Identical policies in this fold share only identical fits.
                cache = {}
                for c in ix.CHAINS:
                    for g in ix.GENERATIONS:
                        key = selected[f"{c}-active", g][0]
                        m, d = meta[key], direct[key]
                        pair = ix.trial._rule(m), ix.trial._rule(d)
                        if pair not in cache:
                            cache[pair] = assess(m, d, fit(m, history), test)
                        costs, events = cache[pair]
                        accum[c-1][g].update(costs)
                        counts[g].update(events)
        for c in ix.CHAINS:
            for g, costs in enumerate(accum[c-1]):
                for k, amount in costs.items():
                    if k not in table:
                        table[k] = [[[] for _ in ix.GENERATIONS] for _ in ix.CHAINS]
                    table[k][c-1][g].append(float(amount/(4*200*ix.N)))
                if original is not None:
                    for k, reference in (("mm", "active_meta"), ("dd", "active_direct"),
                                         ("continue", "active_no_withdraw"), ("all", "trial_all")):
                        old = original[reference][str(c)][g][i]
                        run.check(isclose(old, table[k][c-1][g][i], rel_tol=0, abs_tol=1e-13),
                                  f"Changed historical comparison {reference} {c} {g} {i}")
    for total in counts:
        run.check(total["cases"] == pairs*4*6*ix.N, "Missing observations")
    return dict(pairs=pairs, unused=len(rows)%2, **summarize(table, counts))


def replay(create=False):
    study.validate(study.BASE)
    study.earlier.validate(run.BASE)
    receipts = {}
    for folder, _ in SOURCES.values():
        base = ROOT/folder
        for name, digest in run.read(base/"evaluation.json").items():
            path = (ROOT if "/" in name else base)/name
            run.check(run.digest(path) == digest, "Changed input "+name)
        receipts[folder] = run.digest(base/"evaluation.json")
    compiled = ix.inherited._compile(run.collect(run.BASE)["histories"])
    donor_paths = ix.trial._paths(run.earlier.collect(ROOT/"trial-learning")["histories"])
    old = run.read(study.BASE/"results.json")
    data = {}
    for source, (folder, name) in SOURCES.items():
        rows = run.read(ROOT/folder/"panel.json")[name]
        original = old[name]["losses"] if folder == "index-transfer" else None
        data[source] = evaluate(rows, compiled, donor_paths, original)
        print(source, data[source]["pairs"], "pairs checked", flush=True)
    result = dict(receipts=receipts, code=run.digest(Path(__file__)), results=data)
    run.verify(DEST/"results.json", study.earlier.previous.canonical(result), create=create)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--create", action="store_true")
    replay(parser.parse_args().create)
