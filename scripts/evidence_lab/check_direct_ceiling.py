"""Compute an exploratory label-aware lower bound. Never use it to select a program."""
from __future__ import annotations

import argparse
import json
from scripts.evidence_lab import direct_ceiling, run_direct_review as run


def calculate():
    def get(name):
        return run.read(run.BASE/(name+".json"))
    for k,v in get("evaluation").items():
        run.check(run.digest(run.BASE/(k+".json")) == v, "Invalid source "+k)
    fits = get("fits")
    original = get("results")
    plan, _, _ = run.direct_pairs.design()
    bounds = {}
    for year, table in get("panel").items():
        groups = [run.direct_pairs.episodes(int(year), row, plan) for row in table["rows"]]
        bounds[year] = direct_ceiling.analyse(fits, groups, original[year])
    return dict(cohorts=bounds, evaluation=run.digest(run.BASE/"evaluation.json"),
                implementation=run.digest(run.ROOT/"scripts/evidence_lab/direct_ceiling.py"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="record an unreported bound")
    args = parser.parse_args()
    out = run.BASE/"ceiling.json"
    if args.write and out.exists():
        raise ValueError("Already recorded")
    run.verify(out, json.loads(json.dumps(calculate(), allow_nan=False)), create=args.write)
    print("Exploratory ceiling", run.digest(out))
