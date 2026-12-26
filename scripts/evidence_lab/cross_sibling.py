"""Post hoc decomposition on archived offers. No new fits or model calls."""
from __future__ import annotations

import argparse
from pathlib import Path
import sys
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/"src"))
from agent.scientist.evidence_lab import sibling
from scripts.evidence_lab import check_sibling, run_sibling as run, sibling_panels


def total(rows, trial, keep):
    rule = dict(trial=trial["trial"], keep=keep["keep"])
    chosen = sibling.decide(rule, rows)
    rewards = sibling.gains(rows, chosen)
    # Check each decision, including hybrids that were never made in the experiment.
    scalar = rows.reshape(-1, 7).tolist()
    expected = [check_sibling.act(rule, z) for z in scalar]
    run.check(chosen.ravel().tolist() == expected, "Crossed gate mismatch")
    gain = sum((0, z[3]+z[4], sum(z[3:]))[a] for z, a in zip(scalar, expected, strict=True))
    run.check(int(rewards.sum()) == gain, "Return mismatch")
    return gain


def account(rows, previous, current):
    old = total(rows, previous, previous)
    trial = total(rows, current, previous)
    keep = total(rows, previous, current)
    new = total(rows, current, current)
    interaction = new - trial - keep + old
    return dict(old=old, new=new, trial_only=trial-old, keep_only=keep-old,
                interaction=interaction, change=new-old)


def report(rows, ledger, transitions, unit, arm):
    steps = {}
    for g in range(2, 6):
        effects = []
        for path in range(1, 13):
            history = ledger["histories"][f"{path}-{arm}"]
            row = account(rows, history[g-2]["retained"], history[g-1]["retained"])
            run.check(row["change"] == transitions[str(g)]["by_path"][path-1], "Wrong path")
            effects.append(row)
        sums = {k: sum(x[k] for x in effects) for k in effects[0]}
        denom = 4*unit*len(rows)*48*12
        entry = 2*sums["trial_only"] + sums["interaction"]
        retention = 2*sums["keep_only"] + sums["interaction"]
        run.check(entry+retention == 2*transitions[str(g)]["change"], "Unreconciled changes")
        # The two orders of replacing gates get equal weight.
        steps[str(g)] = dict(raw=sums, by_path=effects, denominator=denom,
                             trial=entry/(2*denom), keep=retention/(2*denom),
                             joint=sums["change"]/denom)
    return steps


def verify(create=False):
    base = run.BASE
    seal = run.read(base/"sealed.json")
    run.check(run.digest(base/"ledger.json") == seal["ledger.json"], "Ledger changed")
    assessment = run.read(base/"assessment.json")
    run.check(all(run.digest(base/key) == value for key, value in assessment.items()),
              "Invalid assessment")
    ledger = run.read(base/"ledger.json")
    transitions = run.read(base/"transitions.json")
    sources = run.read(base/"summary.json")["sources"]
    results = {}
    for k, rows in sibling_panels.assessments().items():
        run.check(run.sha(rows.astype("<i8").tobytes()) == sources[k]["sha256"], "Offer panel")
        results[k] = {a:report(rows, ledger, transitions[k][a], sibling_panels.UNITS[k], a)
                      for a in ("true", "sham")}
    run.preserve(base/"crossed.json", results, create)
    print("Gate decomposition", run.digest(base/"crossed.json"))
    for panel, arms in results.items():
        print(panel, [(g, round(x["trial"], 8), round(x["keep"], 8), round(x["joint"], 8))
                      for g, x in arms["true"].items()])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    verify(parser.parse_args().write)
