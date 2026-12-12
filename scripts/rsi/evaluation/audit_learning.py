"""Descriptive paired audit of closed, externally scored studies. Does not invoke an agent."""

import argparse
import json
from collections import Counter
from pathlib import Path

from scripts.rsi.evaluation.framework_history import digest, read

ARMS = ("before", "after")
PHASES = ("initial", "final")
STATES = {"pass", "fail", "limited", "abstain", "exhausted", "error"}
MODES = {"agent", "scientist", "researcher"}
FACTORS = {"archive", "policy", "updater"}


def require(value, message):
    if not value:
        raise ValueError(message)


def token(value):
    return isinstance(value, str) and bool(value.strip())


def validate_plan(plan):
    require(plan["schema"] == "venus.paired-review.v1", "unsupported study")
    require(plan["scope"] in ("synthetic", "retrospective", "prospective"), "unknown scope")
    common = plan["common"]
    for field in ("rubric", "model", "provider", "harness", "feedback_schedule", "initial_state"):
        require(token(common[field]), f"missing {field}")
    require(type(common["request_limit"]) is int and common["request_limit"] > 0, "invalid request limit")
    arms = plan["arms"]
    require(set(arms) == set(ARMS), "missing arm")
    for arm in arms.values():
        require(set(arm) == FACTORS and all(map(token, arm.values())), "invalid arm definition")
    factors = [key for key in FACTORS if arms["before"][key] != arms["after"][key]]
    require(len(factors) == 1, "vary one factor per comparison")
    assignments = {}
    tests = set()
    for row in plan["assignments"]:
        require(token(row["id"]) and row["id"] not in assignments, "duplicate allocation")
        require(row["mode"] in MODES and token(row["block"]), "unknown mode or block")
        require(row["exposure"] in ("seen", "unseen", "unknown"), "unknown exposure")
        for phase in PHASES:
            key = row[phase]
            require(token(key) and key not in tests, "repeated test material")
            tests.add(key)
        assignments[row["id"]] = row
    require(assignments, "empty study")
    return factors[0], assignments


def observations(plan, assignments, report, arm):
    require(report["plan_digest"] == digest(plan), "different assignment plan")
    require(report["arm"] == arm and report["configuration"] == plan["arms"][arm], "different arm")
    require(digest(report["common"]) == digest(plan["common"]), "changed controls")
    results = {}
    for row in report["results"]:
        key = row["id"]
        require(key in assignments and key not in results, "unexpected or repeated allocation")
        for phase in PHASES:
            require(row[phase]["test"] == assignments[key][phase], "substituted assessment")
            require(row[phase]["status"] in STATES, "invalid outcome")
        cost = row["requests"]
        require(type(cost) is int and 0 <= cost <= plan["common"]["request_limit"], "invalid cost")
        results[key] = row
    return results


def audit(plan, before, after):
    factor, assignments = validate_plan(plan)
    runs = {arm: observations(plan, assignments, data, arm) for arm, data in zip(ARMS, (before, after), strict=True)}
    groups = {}
    for key, row in assignments.items():
        group = (row["mode"], row["exposure"])
        groups.setdefault(group, []).append(key)

    output = []
    for (mode, exposure), keys in sorted(groups.items()):
        stats = {}
        for arm, rows in runs.items():
            observed = [rows[k] for k in keys if k in rows]
            counts = {p: Counter(row[p]["status"] for row in observed) for p in PHASES}
            stats[arm] = {
                "missing": len(keys) - len(observed),
                "recorded_requests": sum(r["requests"] for r in observed),
                "outcomes": counts,
                "gain_count": counts["final"]["pass"] - counts["initial"]["pass"],
                "lost_passes": sum(
                    r["initial"]["status"] == "pass" and r["final"]["status"] != "pass" for r in observed
                ),
            }
        complete = all(not stat["missing"] for stat in stats.values())
        diff = stats["after"]["gain_count"] - stats["before"]["gain_count"]
        output.append(
            {
                "mode": mode,
                "exposure": exposure,
                "allocated_per_arm": len(keys),
                "blocks": len({assignments[k]["block"] for k in keys}),
                "arms": stats,
                "difference_in_gains_pp": 100 * diff / len(keys) if complete else None,
            }
        )
    return {
        "schema": "venus.paired-review.summary.v1",
        "scope": plan["scope"],
        "plan_digest": digest(plan),
        "input_digests": [digest(before), digest(after)],
        "changed_factor": factor,
        "groups": output,
        "descriptive_only": True,
        "complete": all(g["difference_in_gains_pp"] is not None for g in output),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("reports", type=Path, nargs="*", help="Closed before and after JSON files, in that order")
    args = parser.parse_args()
    plan = read(args.plan)
    if not args.reports:
        validate_plan(plan)
        print(digest(plan))
        return 0
    if len(args.reports) != 2:
        parser.error("supply either a plan alone or a plan and both closed reports")
    report = audit(plan, *map(read, args.reports))
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
