"""Offline verification, including the paired prompts and descriptive transitions.

By default nothing is written. Use --score only when first creating results from
a sealed collection. No command here starts a model or replaces an artifact.
"""
import argparse
from collections import Counter
from datetime import datetime
from itertools import product
from pathlib import Path
import sys

import numpy as np

# Launch from a checkout or the offline archive without an editable install.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]/"src"))

from scripts.evidence_lab import (
    check_sibling_binding, evaluate_sibling, run_sibling as run,
    sibling_panels, sibling_scores, sibling_targets,
)
from agent.scientist.evidence_lab import sibling as policy

BASE = run.BASE


def binding(ledger):
    plan = run.read(BASE/"plan.json")
    receipts = {k: run.read(BASE/"calls"/(k+".json")) for k in ledger["usage"]}
    result = check_sibling_binding.verify(
        ledger, sibling_panels.development(), sibling_panels.failures, plan["seed"], receipts)
    stamps = [datetime.fromisoformat(receipts[k]["started"]) for k in receipts]
    locks = [datetime.fromisoformat(run.read(BASE/f)["at"])
             for f in ("plan.json", "analysis.json", "targets_plan.json")]
    run.check(locks == sorted(locks) and locks[0] < min(stamps), "Late collection plan")
    result["starts_before_locks"] = [sum(t < at for t in stamps) for at in locks]
    result["finishes_before_locks"] = [
        sum(datetime.fromisoformat(r["finished"]) < at for r in receipts.values())
        for at in locks]
    return result


def changes(rows, before, after, unit):
    """Sum gains and losses by action pair on a fixed assessment panel."""
    panel = np.broadcast_to(rows, (*before.shape, 7))
    actual = policy.gains(panel, after) - policy.gains(panel, before)
    terminal = panel[..., 5] + panel[..., 6]

    def wrong(action):
        return np.where(action == 2, terminal < 0, terminal > 0)

    previous, current = wrong(before), wrong(after)
    admitted = (after > 0).astype(np.int64) - (before > 0)
    kept = (after == 2).astype(np.int64) - (before == 2)
    trial = admitted * (panel[..., 3] + panel[..., 4])
    later = kept * terminal
    run.check(np.array_equal(actual, trial + later), "Trial and retention effects")
    pairs = {}
    for i, j in product(range(3), repeat=2):
        take = (before == i) & (after == j)
        gains = actual[take]
        pairs[policy.LABELS[i]+policy.LABELS[j]] = dict(
            count=int(take.sum()), improved=int((gains > 0).sum()), harmed=int((gains < 0).sum()),
            corrected=int((take & previous & ~current).sum()),
            introduced=int((take & ~previous & current).sum()),
            still_wrong=int((take & previous & current).sum()), tied=int((take & (terminal == 0)).sum()),
            credit=int(gains[gains > 0].sum()), loss=-int(gains[gains < 0].sum()),
            trial=int(trial[take].sum()), terminal=int(later[take].sum()))
    run.check(sum(x["count"] for x in pairs.values()) == before.size, "Action coverage")
    return dict(denominator=4*unit*before.size, change=int(actual.sum()), pairs=pairs,
                by_path=actual.sum(axis=(1, 2)).tolist())


def transitions(ledger, rows, record, arm):
    def decide(g):
        return sibling_scores.programs(sibling_scores.rules(ledger, arm, g, False), rows)

    def total(g):
        cells = record["packets_by_rule"][f"{arm}_retained_{g}"]
        return sum(map(sum, cells))

    previous = decide(1)
    reports = {}
    for g in range(2, 6):
        current = decide(g)
        report = changes(rows, previous, current, record["unit"])
        run.check(report["change"] == total(g)-total(g-1), "Transition return")
        if arm == "true":
            observed = Counter()
            for key, item in report["pairs"].items():
                observed[key[1]] += item["introduced"] + item["still_wrong"]
            run.check([observed[k] for k in policy.LABELS] ==
                      record["diagnostics"][str(g)]["mistakes"], "Terminal errors")
        reports[str(g)] = report
        previous = current
    return reports


def audit(create):
    evaluate_sibling.verify_freeze()
    ledger = run.collect()
    proof = binding(ledger)
    run.preserve(BASE/"binding.json", proof, create)
    summary = run.read(BASE/"summary.json")
    observed = summary["usage"]["physical"]
    evidence = proof["physical"]
    run.check(observed["n"] == evidence["slots"] and
              observed["delivery"].get("valid", 0) == evidence["slots"] - evidence["failed"],
              "Delivery counts")
    for key, value in evidence["known"].items():
        field = observed["fields"][key]
        run.check(value == (field["known"] or 0) and evidence["missing"][key] == field["unknown"],
                  "Token totals")
    run.check(len(proof["exposed_paths"]) == summary["coverage"]["exposure"], "Exposure counts")
    details = {}
    for key, rows in sibling_panels.assessments().items():
        record = run.read(BASE/(key+".json"))
        details[key] = {a: transitions(ledger, rows, record, a) for a in ("true", "sham")}
    run.preserve(BASE/"transitions.json", details, create)
    print("Bindings", proof["bindings_verified"], "clock", proof["timing"],
          "transitions", run.digest(BASE/"transitions.json"), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--score", action="store_true")
    args = parser.parse_args()
    evaluate_sibling.evaluate(args.score)
    # Both entry points accept exactly the same --score argument.
    sibling_targets.main()
    audit(args.score)
    from scripts.evidence_lab import edits_sibling
    edits_sibling.verify(args.score)
    from scripts.evidence_lab import cross_sibling, loss_sibling
    cross_sibling.verify(args.score)
    loss_sibling.verify(args.score)
