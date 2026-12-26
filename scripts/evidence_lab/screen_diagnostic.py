"""Exploratory replay of local decision errors with subsequent proposals fixed."""
from __future__ import annotations

import argparse
import json
from statistics import mean

from . import screen_trials as trials
from .screen_release import read_test
from agent.scientist.evidence_lab import screening as sc


def regret(action, delta):
    return max(0., delta) - int(action == "accept")*delta


def explain(item, blocks, hold):
    parent, candidate = item["parent"], item["proposal"]
    g = item["generation"]
    if candidate is None:
        return dict(slot=item["slot"], action="failed", error=item["error"])
    impacts = {}
    for stage in ("gate", "audit", "feedback", "unseen"):
        rows = hold if stage == "unseen" else blocks[f"g{g}-{stage}"]
        a, b = sc.by_family(rows, parent), sc.by_family(rows, candidate)
        impacts[stage] = {k: b[k] - a[k] for k in a}
    gate, audit, future, unseen = [mean(impacts[k].values()) for k in impacts]
    actions = {"observed": sc.decision(item["rule"], gate, audit), "fixed": sc.decision(sc.BASE, gate, audit),
               "keep": "reject", "replace": "accept"}
    if actions["observed"] != item["action"] or sc.mistake(item["action"], future) != item["event"]:
        raise ValueError("Inconsistent development decision")
    removed = {}
    for phase in ("gate", "audit"):
        for name, values in impacts[phase].items():
            reduced = mean(value for key, value in impacts[phase].items() if key != name)
            alternative = sc.decision(item["rule"], reduced if phase == "gate" else gate,
                                      reduced if phase == "audit" else audit)
            if alternative != item["action"]:
                removed[name] = dict(phase=phase, action=alternative)
    return dict(slot=item["slot"], action=item["action"], event=item["event"], impacted_by_deletion=removed,
                future=future, unseen=unseen, external_event=sc.mistake(item["action"], unseen),
                by_family=impacts, alternatives=actions,
                regret={k: regret(v, unseen) for k, v in actions.items()})


def replay():
    paths, _ = trials.run()
    hold = read_test(trials.BASE)["test"]
    blocks = trials.load(trials.BASE)
    entries = []
    for (chain, arm), history in paths.items():
        for item in history:
            entries.append(dict(chain=chain, arm=arm, generation=item["generation"], **explain(item, blocks, hold)))
    return entries


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    path = trials.BASE / "diagnostic.json"
    entries = replay()
    if args.write and not path.exists():
        trials.runner.save(path, entries)
    if json.loads(path.read_bytes()) != entries:
        raise ValueError("Diagnostic changed")
    for g in range(1, 5):
        valid = [r for r in entries if r["generation"] == g and r["arm"] == "feedback" and "regret" in r]
        if valid:
            print("G" + str(g), len(valid), "gate or audit sensitive", sum(bool(x["impacted_by_deletion"]) for x in valid),
                  {k: round(100*mean(x["regret"][k] for x in valid), 3) for k in valid[0]["regret"]})
