"""Compare at least three ordered versions on one fixed, externally assessed panel.

All inputs are JSON. This module never invokes an agent or loads a model.
"""

import argparse
import json
from collections import Counter, defaultdict
from itertools import pairwise
from pathlib import Path
from statistics import mean

from scripts.rsi.evaluation.audit_learning import (
    ARMS,
    PHASES,
    SCORED,
    V2,
    fingerprint,
    observations,
    paired_effect,
    require,
    token,
    validate_plan,
)
from scripts.rsi.evaluation.framework_history import digest, read

SCHEMA = "venus.learning-series.v1"


def pair_plan(plan, left, right):
    versions = dict(zip(ARMS, (left, right), strict=True))
    return {
        "schema": V2,
        "scope": plan["scope"],
        "common": plan["common"],
        "assignments": plan["assignments"],
        "arms": {k: v["configuration"] for k, v in versions.items()},
        "prior_material_sha256": {k: v["prior_material_sha256"] for k, v in versions.items()},
    }


def validate_series(plan):
    require(plan["schema"] == SCHEMA, "unsupported series")
    versions = plan["versions"]
    require(isinstance(versions, list) and len(versions) >= 3, "need at least three versions")
    limit = plan["common"]["total_request_limit"]
    require(type(limit) is int and limit > 0, "invalid total request limit")
    previous = None
    ids, configurations, factors = set(), set(), set()
    for item in versions:
        key = item["id"]
        require(token(key) and key not in ids and item["parent"] == previous, "broken version order")
        cfg = digest(item["configuration"])
        require(cfg not in configurations, "repeated configuration")
        previous = key
        ids.add(key)
        configurations.add(cfg)
    # Exposure is derived for the entire series, never supplied as a pair-level label.
    require(all("exposure" not in row for row in plan["assignments"]), "omit declared exposure")
    for left, right in pairwise(versions):
        factor, _ = validate_plan(pair_plan(plan, left, right))
        factors.add(factor)
    require(len(factors) == 1, "different interventions across revisions")
    tested = {h for row in plan["assignments"] for h in row["material_sha256"].values()}
    for task in plan["assignments"]:
        feedback = task["feedback_sha256"]
        require(isinstance(feedback, list) and all(map(fingerprint, feedback)), "invalid feedback schedule")
        require(not tested.intersection(feedback), "assessment reused as feedback")
        messages = task["feedback_message_sha256"]
        require(
            isinstance(messages, list) and len(feedback) == len(messages) and all(map(fingerprint, messages)),
            "invalid feedback message schedule",
        )
    return factors.pop()


def prepare(plan, reports):
    """Validate one report per version before computing any endpoint."""
    versions = plan["versions"]
    require(len(versions) == len(reports), "one report per version required")
    plan_hash = digest(plan)
    tasks = {r["id"]: r for r in plan["assignments"]}
    runs, costs, incomplete = {}, {}, defaultdict(set)
    for index, (version, report) in enumerate(zip(versions, reports, strict=True)):
        key = version["id"]
        require(report["version"] == key and report["plan_digest"] == plan_hash, "different version or series")
        require(digest(report["configuration"]) == digest(version["configuration"]), "different version settings")
        # Reuse the paired validator to check controls, test names, digests, statuses and per-task caps.
        p = pair_plan(plan, version, versions[0 if index else 1])
        rows = observations(p, tasks, dict(report, arm="before", plan_digest=digest(p)), "before")
        shared = report["shared_requests"]
        require(type(shared) is int and shared >= 0, "invalid shared cost")
        for task_id, row in rows.items():
            offered = tasks[task_id]["feedback_sha256"]
            received = row["feedback_sha256"]
            require(isinstance(received, list) and received == offered[: len(received)], "changed feedback or order")
            require(
                row["feedback_message_sha256"] == tasks[task_id]["feedback_message_sha256"][: len(received)],
                "changed feedback content",
            )
            if len(received) != len(offered):
                incomplete[task_id].add(key)
        requests = sum(r["requests"] for r in rows.values())
        require(requests + shared <= plan["common"]["total_request_limit"], "exceeded version budget")
        costs[key] = {
            "shared": shared,
            "assignments": requests,
            "recorded_total": shared + requests,
            "missing_assignments": len(tasks) - len(rows),
            "short_feedback": sum(key in vs for vs in incomplete.values()),
        }
        runs[key] = rows
    return runs, costs, incomplete


def group_summary(tasks, runs, ids, inactive, limits, factor, panel):
    keys = [r["id"] for r in tasks]
    grouped = defaultdict(list)
    for task in tasks:
        grouped[task["block"]].append(task["id"])
    common = [k for k in keys if k not in inactive]
    observations_by_version = {}
    for v, rows in runs.items():
        counts = {p: Counter(rows[k][p]["status"] for k in keys if k in rows) for p in PHASES}
        observations_by_version[v] = {
            "outcomes": counts,
            "missing": sum(k not in rows for k in keys),
            "delivery_gain_count": counts["final"]["pass"] - counts["initial"]["pass"],
            "scored_gain_count": sum(
                int(rows[k]["final"]["status"] == "pass") - int(rows[k]["initial"]["status"] == "pass") for k in common
            ),
        }
    exclusions = Counter(reason for k in keys for reason in inactive.get(k, ()))
    if exclusions:
        limits = [*limits, *sorted(exclusions)]
    if factor != "updater":
        limits = [*limits, "not_an_updater_comparison"]
    if panel == "no_feedback":
        limits = [*limits, "no_feedback_control"]
    contrasts = []
    for left, right in [*pairwise(ids), (ids[0], ids[-1])]:
        pair = {"before": runs[left], "after": runs[right]}
        # Never silently switch to pair-specific complete cases when a third version has missing data.
        joint = paired_effect(pair, common)
        joint["excluded"] = len(keys) - len(common)
        by_block = {}
        for block, block_keys in sorted(grouped.items()):
            included = [k for k in block_keys if k not in inactive]
            change = paired_effect(pair, included)
            by_block[block] = {
                "assigned": len(block_keys),
                "common": len(included),
                "difference_pp": change["difference_in_gains_pp"],
                "gain_pp": change["gain_pp"],
            }
        weighted, gains, relative_only = None, None, None
        if len(common) == len(keys):
            weighted = mean(b["difference_pp"] for b in by_block.values())
            gains = {arm: mean(b["gain_pp"][arm] for b in by_block.values()) for arm in ARMS}
            relative_only = weighted > 0 and gains["after"] <= 0
        contrasts.append(
            {
                "before": left,
                "after": right,
                "jointly_scored": joint,
                "by_block": by_block,
                "all_assigned_equal_block_difference_pp": weighted,
                "equal_block_gain_pp": gains,
                "relative_without_after_gain_equal_block": relative_only,
                "matched_updater_difference_pp": None if limits else weighted,
            }
        )
    return {
        "assigned": len(keys),
        "common_scored": len(common),
        "exclusion_counts": dict(exclusions),
        "updater_comparison_limits": limits,
        "versions": observations_by_version,
        "contrasts": contrasts,
    }


def audit_series(plan, reports):
    factor = validate_series(plan)
    runs, costs, incomplete = prepare(plan, reports)
    ids = list(runs)
    histories = [v["prior_material_sha256"] for v in plan["versions"]]
    limits = []
    if any(c["missing_assignments"] for c in costs.values()):
        limits.append("incomplete_version_cost")
    known = [set(items) for items in histories if items is not None]
    if len(known) != len(ids):
        limits.append("inventory_unknown")
    if any(items != known[0] for items in known):
        limits.append("inventory_mismatch")
    prior = set().union(*known)
    groups = defaultdict(list)
    inactive = {}
    for row in plan["assignments"]:
        key = row["id"]
        panel = "feedback" if row["feedback_sha256"] else "no_feedback"
        overlap = bool(prior.intersection(row["material_sha256"].values()))
        exposure = "seen_in_any_version" if overlap else ("unknown" if len(known) != len(ids) else "unseen")
        groups[row["mode"], panel, exposure].append(row)
        reasons = []
        if any(key not in rows for rows in runs.values()):
            reasons.append("missing")
        if any(rows[key][p]["status"] not in SCORED for rows in runs.values() if key in rows for p in PHASES):
            reasons.append("not_scored")
        if key in incomplete:
            reasons.append("incomplete_feedback")
        if reasons:
            inactive[key] = reasons
    summaries = []
    for (mode, panel, exposure), tasks in sorted(groups.items()):
        barriers = list(limits)
        if exposure == "seen_in_any_version":
            barriers.append("prior_exposure")
        summary = group_summary(tasks, runs, ids, inactive, barriers, factor, panel)
        summaries.append(dict(summary, mode=mode, panel=panel, exposure=exposure))
    return {
        "schema": "venus.learning-series.summary.v1",
        "plan_digest": digest(plan),
        "scope": plan["scope"],
        "versions": ids,
        "report_digests": dict(zip(ids, map(digest, reports), strict=True)),
        "changed_factor": factor,
        "costs": costs,
        "groups": summaries,
        "descriptive_only": True,
        "complete": not any(c["missing_assignments"] for c in costs.values()),
        "fully_scored": not any("missing" in r or "not_scored" in r for r in inactive.values()),
        "feedback_complete": not incomplete and not any(c["missing_assignments"] for c in costs.values()),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("reports", type=Path, nargs="*")
    args = parser.parse_args()
    try:
        plan = read(args.plan)
        if not args.reports:
            validate_series(plan)
            print(digest(plan))
            return 0
        result = audit_series(plan, [read(p) for p in args.reports])
    except (KeyError, TypeError, ValueError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
    return 0 if result["fully_scored"] and result["feedback_complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
