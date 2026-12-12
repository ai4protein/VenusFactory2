"""Summarize a closed evaluation and audit first exposure to program history.

This reader uses saved metrics and allocations only. It never loads a fitted
object or edits the input files. A first exposure within a unit does not prove
that a recipient is new to the broader project.
"""

import argparse
import json
from collections import Counter, defaultdict
from hashlib import sha256
from math import isfinite
from pathlib import Path


def check(ok, message):
    if not ok:
        raise ValueError(message)


def error(value):
    check(type(value) in (int, float) and isfinite(value) and value >= 0, "invalid RMSE")
    return value


def compare(candidate, control):
    gap = error(candidate) - error(control)
    tolerance = 1e-12 * max(1, control)
    return "tie" if abs(gap) <= tolerance else ("win" if gap < 0 else "loss")


def summarize_scores(report):
    check(report["status"] == "completed", "evaluation incomplete")
    groups = defaultdict(Counter)
    by_control = defaultdict(Counter)
    tasks, entries, batches = set(), set(), set()
    for batch in report["batches"]:
        batch_id = batch["batch_id"]
        check(batch_id not in batches, "duplicate batch")
        batches.add(batch_id)
        goal = batch["original_goal_status"]
        groups["total"]["goals"] += 1
        groups["goal/" + goal]["goals"] += 1
        for row in batch["rows"]:
            task = row["task_id"]
            check(task and task not in tasks and batch_id == row["batch_id"], "duplicate or misplaced task")
            tasks.add(task)
            counts = Counter(allocated=1)
            controls = {}
            methods = set()
            for control in row["controls"]["outcomes"]:
                method = control["method"]
                check(method and method not in methods, "duplicate comparator")
                methods.add(method)
                if control["status"] == "completed":
                    controls[method] = error(control["metrics"]["rmse"])
                else:
                    counts["unavailable_controls"] += 1
            counts["control_fits"] = len(controls)
            if row["evaluation_status"] == "scored":
                entry = row["entry_id"]
                check(
                    row["verified_callable"] is True and entry and entry not in entries,
                    "missing or duplicate verified entry",
                )
                entries.add(entry)
                check(controls, "no completed comparator")
                metric = row["final_metrics"]
                rmse = error(metric["rmse"])
                counts["scored"] = 1
                counts["positive"] = int(error(metric["mse"]) < error(metric["training_mean_mse"]))
                counts[compare(rmse, min(controls.values()))] += 1
                for method, reference in controls.items():
                    by_control[method][compare(rmse, reference)] += 1
            else:
                check(
                    row["evaluation_status"] == "no_published_model"
                    and row["final_metrics"] is None
                    and not row["entry_id"]
                    and row["verified_callable"] is False,
                    "ambiguous missing score",
                )
                counts["missing"] = 1
            for key in ("total", "study/" + row["study"], "goal/" + goal):
                groups[key].update(counts)
    check(len(tasks) == report["allocated"] == report["assessed"] > 0, "allocation mismatch")
    check(len(entries) == report["future_scored"] == report["verified_callable"], "entry mismatch")
    check(len(tasks) - len(entries) == report["without_scored_model"], "missing count mismatch")
    return {
        "original_campaign_status": report["original_campaign_status"],
        "groups": dict(groups),
        "paired_comparators": dict(by_control),
    }


def summarize_history(report):
    check(report["status"] == "passed" and report["studies"], "missing history audit")
    counts = defaultdict(Counter)
    for study, panel in report["studies"].items():
        check(panel["units"], "empty study")
        for unit in panel["units"].values():
            seen = set()
            previous = -1
            subtotal = Counter(units=1, exposed_cycles=0, new=0, repeated=0)
            for cycle in unit["develop_cycles"]:
                index, targets, requests = cycle["index"], cycle["allocated_targets"], cycle["requests"]
                check(type(index) is int and index > previous, "cycle order or duplicate")
                previous = index
                check(
                    isinstance(targets, list)
                    and all(isinstance(t, str) and t for t in targets)
                    and len(set(targets)) == len(targets),
                    "invalid recipient set",
                )
                check(type(requests) is int and requests >= 0, "invalid request count")
                if not requests:
                    continue
                exposed = bool(cycle["source_hashes"])
                check(cycle["history_exposed"] is exposed, "history and source records disagree")
                if exposed:
                    check(unit["arm"] != "no_history", "control exposed to history")
                    subtotal["exposed_cycles"] += 1
                    subtotal["new"] += len(set(targets) - seen)
                    subtotal["repeated"] += len(seen.intersection(targets))
                seen.update(targets)
            for key in ("total", study + "/" + unit["arm"]):
                counts[key].update(subtotal)
        for arm, declared in panel["arms"].items():
            observed = counts[study + "/" + arm]
            for name, field in (
                ("units", "units"),
                ("exposed_cycles", "exposed_cycles"),
                ("new", "new_recipient_occurrences"),
                ("repeated", "previously_seen_recipient_occurrences"),
            ):
                check(observed[name] == declared[field], "history counts disagree")
        check({unit["arm"] for unit in panel["units"].values()} == set(panel["arms"]), "missing arm")
    return dict(counts)


def audit(scores, replay, history):
    blobs = {
        key: Path(path).read_bytes() for key, path in (("scores", scores), ("replay", replay), ("history", history))
    }
    check(not Path(scores).samefile(replay), "separate score and replay files required")
    check(blobs["scores"] == blobs["replay"], "score and replay reports differ")
    return {
        "sha256": {k: sha256(v).hexdigest() for k, v in blobs.items()},
        "scores": summarize_scores(json.loads(blobs["scores"])),
        "within_unit_exposure": summarize_history(json.loads(blobs["history"])),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("scores", "replay", "history"):
        parser.add_argument(name, type=Path)
    print(json.dumps(audit(**vars(parser.parse_args())), indent=2, sort_keys=True))
