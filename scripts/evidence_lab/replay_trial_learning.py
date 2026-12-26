"""Run offline checks on the archived two-period decision study."""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import json

from scripts.evidence_lab import (check_trial_intervals, check_trial_learning, check_trial_ledger,
                                  evaluate_trial_learning)


def primary():
    values = evaluate_trial_learning.evaluate()
    return {"groups": values["support"]["topics"], "arms": len(values["components"])}


def replay(workers=1):
    jobs = (primary, check_trial_ledger.verify, check_trial_learning.verify, check_trial_intervals.verify)
    if workers > 1:
        with ProcessPoolExecutor(max_workers=workers) as executor:
            results = list(executor.map(_run, jobs))
    else:
        results = [job() for job in jobs]
    main, ledger, points, uncertainty = results
    if (points["slots"] != 78 or ledger["verified_transitions"] != 120 or points["groups"] != main["groups"]
            or ledger["decisions_sha256"] != points["decisions_sha256"]
            or points["verified_losses"] != 2*6*6*main["arms"]*main["groups"]):
        raise ValueError("Inconsistent counts or decision hashes across reconstructions")
    return dict(**main, attempts=points["slots"], errors=ledger["failed_slots"],
                changes=ledger["verified_transitions"], losses=points["verified_losses"],
                max_abs_error=points["max_abs_error"], receipts=ledger["seal_sha256"],
                estimates=points["estimates"], intervals=uncertainty)


def _run(fn):
    return fn()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--workers", type=int, default=1, choices=range(1, 5))
    print(json.dumps(replay(p.parse_args().workers), indent=2, sort_keys=True))
