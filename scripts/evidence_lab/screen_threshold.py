"""Post hoc attribution of the observed cost of changing the first threshold."""
from __future__ import annotations

import argparse
from collections import Counter
from itertools import permutations
import json
from statistics import mean

from . import govern_screening as study

BASE = study.BASE


def estimate(changes, rule):
    counts, costs = Counter(), Counter()
    for x, y, z in permutations(changes, 3):
        action = study.rules.act(rule, x, y)
        counts[action] += 1
        costs[action] += max(0., z) - int(action == "accept")*z
    n = sum(counts.values())
    return {"regret": sum(costs.values())/n, "actions": dict(counts),
            "costs": {a: costs[a]/n for a in ("accept", "reject", "rollback")}}


def variants(p):
    return dict(observed=p, restore_first=dict(p, gate=0), change_first_only=dict(study.rules.INITIAL, gate=p["gate"]),
                initial=study.rules.INITIAL)


def analyze(base=BASE):
    paths, _ = study.run(base)
    original = json.loads((base / "results.json").read_bytes())
    tables = json.loads((base.parent / "external" / "directed.json").read_bytes())
    physical = {r["slot"]: r["proposal"] for path in paths.values() for r in path}
    out = {"gate_values": dict(Counter(str(r["gate"]) for r in physical.values() if r)), "years": {}}
    for year, table in tables.items():
        d = list(table["families"].values())
        detail = {name: [] for name in variants(study.rules.INITIAL)}
        for c in study.t.CHAINS:
            p = study.state(paths[c, "history"])
            for name, r in variants(p).items():
                detail[name].append(estimate(d, r))
        summary = {}
        for name, members in detail.items():
            summary[name] = dict(pp=100*mean(x["regret"] for x in members),
                                 actions=dict(sum((Counter(x["actions"]) for x in members), Counter())),
                                 cost_pp={k: 100*mean(x["costs"][k] for x in members)
                                          for k in ("accept", "reject", "rollback")})
        actual = original[year]["curves"]["history"][-1]["pp"]
        study.check(abs(summary["observed"]["pp"] - actual) < 1e-9, "G4 mismatch")
        out["years"][year] = dict(signs=dict(Counter("positive" if v > 0 else "negative" if v < 0
                                                    else "zero" for v in d)), summary=summary)
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    results = analyze()
    path = BASE / "threshold.json"
    if args.write and not path.exists():
        study.save(path, results)
    study.check(json.loads(path.read_bytes()) == results, "Threshold analysis changed")
    for y, row in results["years"].items():
        print(y, row["signs"])
        for k, v in row["summary"].items():
            print(k, round(v["pp"], 5), v["actions"], {a: round(b, 4) for a, b in v["cost_pp"].items()})
