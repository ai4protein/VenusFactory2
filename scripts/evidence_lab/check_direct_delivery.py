"""Replay recorded proposals after jointly masking each incomplete path-round."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from scripts.evidence_lab import direct_delivery, run_direct_review as run


def record(stem, obj, create):
    path = run.BASE/(stem+".json")
    if create and path.exists():
        raise ValueError("Already written "+stem)
    run.verify(path, json.loads(json.dumps(obj, allow_nan=False)), create=create)
    print(stem, run.digest(path), flush=True)


def compute(freeze=False, create=False):
    def read(stem):
        return run.read(run.BASE/(stem+".json"))
    def check(stem):
        for name, expected in read(stem).items():
            run.check(run.digest(run.BASE/(name+".json")) == expected, "Changed input "+name)
    check("frozen")
    if freeze:
        run.check(not create and not any((run.BASE/(k+".json")).exists()
                                        for k in ("panel", "results", "evaluation")), "Already open")
    plan, batches, calibration = run.direct_pairs.design()
    frozen = direct_delivery.freeze(read("decisions")["histories"], batches, calibration)
    files = [Path(__file__), Path(direct_delivery.__file__), run.BASE/"DELIVERY.md", run.BASE/"frozen.json"]
    lock = {k.name: run.digest(k) for k in files}
    record("delivery_fits", dict(hashes=lock, plan=frozen), freeze)
    if freeze:
        return
    check("evaluation")
    fits, original = read("fits"), read("results")
    years = {}
    for year, cohort in read("panel").items():
        groups = [run.direct_pairs.episodes(int(year), row, plan) for row in cohort["rows"]]
        years[year] = direct_delivery.assess(frozen, groups, original[year], fits)
    record("delivery_results", years, create)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    opt = parser.add_mutually_exclusive_group()
    opt.add_argument("--freeze", action="store_true")
    opt.add_argument("--write", action="store_true")
    args = parser.parse_args()
    compute(args.freeze, args.write)
