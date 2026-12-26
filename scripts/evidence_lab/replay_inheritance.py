"""Reconstruct both stages, verify held-out estimates and check the axis diagnostics."""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
import json
from pathlib import Path

from scripts.evidence_lab import check_inheritance_ledger, check_inheritance_transfer
from scripts.evidence_lab import evaluate_inheritance as study, inheritance_axes as axes, inheritance_offers as offers

run = study.run


def inputs(base):
    return {p.name: run.digest(p) for p in
            (base/"analysis.json", base/"axes.md", Path(__file__), Path(axes.__file__), Path(offers.__file__))}


def freeze(base=run.BASE):
    study.validate(base)
    run.check(not any((base/p).exists() for p in ("panel.json", "results.json", "axes.json", "axes-lock.json")),
              "Cannot register a sensitivity after evaluation")
    run.verify(base/"axes-lock.json", dict(frozen=datetime.now(timezone.utc).isoformat(),
                                           inputs=inputs(base)), create=True)
    print("Diagnostic receipt", run.digest(base/"axes-lock.json"))


def sensitivity(base=run.BASE, create=False):
    run.check(run.read(base/"axes-lock.json")["inputs"] == inputs(base), "Changed diagnostics")
    rows = run.read(base/"panel.json")["rows"]
    paths = run.read(base/"decisions.json")["histories"]
    tables = run.read(base/"results.json")["tables"]
    value = axes.analyse(paths, rows, tables)
    run.verify(base/"axes.json", study.previous.canonical(value), create=create)
    detail = offers.analyse(paths, rows)
    run.verify(base/"offers.json", study.previous.canonical(detail), create=create)
    return dict(axes=run.digest(base/"axes.json"), offers=run.digest(base/"offers.json"))


def evaluate():
    return study.evaluate()["statistics"]["panel"]


def replay(workers=1):
    jobs = (evaluate, check_inheritance_ledger.verify, check_inheritance_transfer.verify, sensitivity)
    if workers > 1:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            results = [pool.submit(job) for job in jobs]
            panel, ledger, transfer, extra = [job.result() for job in results]
    else:
        panel, ledger, transfer, extra = [job() for job in jobs]
    run.check(panel["pairs"] == transfer["pairs"] and transfer["donor_slots"] == 78
              and transfer["verified_intervals"] == 12 and ledger["verified_transitions"] == 120
              and transfer["verified_cells"] == 4*6*5*6*panel["pairs"]
              and transfer["decisions_sha256"] == ledger["decisions_sha256"], "Conflicting reconstructions")
    return dict(panel=panel, failures=ledger["failed_slots"], cells=transfer["verified_cells"],
                max_abs_error=transfer["max_abs_error"], verified_intervals=transfer["verified_intervals"],
                decisions=transfer["decisions_sha256"], axes=extra)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_mutually_exclusive_group()
    commands.add_argument("--freeze", action="store_true")
    commands.add_argument("--archive", action="store_true")
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=1)
    options = parser.parse_args()
    if options.freeze:
        freeze()
    elif options.archive:
        study.evaluate()
        print("Diagnostics", sensitivity(create=True))
    else:
        print(json.dumps(replay(options.workers), indent=2, sort_keys=True))
