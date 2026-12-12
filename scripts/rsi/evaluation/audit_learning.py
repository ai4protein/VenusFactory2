"""Descriptive paired audit of closed, externally scored studies. Does not invoke an agent."""

import argparse
import json
import re
from collections import Counter
from pathlib import Path

from scripts.rsi.evaluation.framework_history import digest, read

ARMS = ("before", "after")
PHASES = ("initial", "final")
STATES = {"pass", "fail", "limited", "abstain", "exhausted", "error"}
MODES = {"agent", "scientist", "researcher"}
FACTORS = {"archive", "policy", "updater"}
V2 = "venus.paired-review.v2"
SCORED = {"pass", "fail"}


def require(value, message):
    if not value:
        raise ValueError(message)


def token(value):
    return isinstance(value, str) and bool(value.strip())


def fingerprint(value):
    return isinstance(value, str) and bool(re.fullmatch("[a-f0-9]{64}", value))


def exposure_lists(plan):
    if plan["schema"] != V2:
        return None
    require(fingerprint(plan["common"]["rubric_sha256"]), "invalid rubric digest")
    history = plan["prior_material_sha256"]
    require(set(history) == set(ARMS), "missing prior material inventory")
    inventories = []
    for arm in ARMS:
        rows = history[arm]
        if rows is None:
            inventories.append(None)
            continue
        require(isinstance(rows, list) and all(map(fingerprint, rows)), "invalid prior material digest")
        require(len(rows) == len(set(rows)), "duplicate prior material digest")
        inventories.append(set(rows))
    return inventories


def classify(materials, histories):
    if any(known is None for known in histories):
        return "unknown"
    before, after = (known & materials for known in histories)
    if before != after:
        return "mixed"
    return "seen" if before else "unseen"


def inventory_match(histories):
    if histories is None:
        return "declared_only"
    if any(known is None for known in histories):
        return "unknown"
    return "equal" if histories[0] == histories[1] else "different"


def phase_exposure(assignments, keys, histories):
    """Count prior exposure separately in each arm and phase, including missing results."""

    def counts(phase, known):
        if known is None:
            return {"seen": 0, "unseen": 0, "unknown": len(keys)}
        seen = sum(assignments[k]["material_sha256"][phase] in known for k in keys)
        return {"seen": seen, "unseen": len(keys) - seen, "unknown": 0}

    return {
        phase: {arm: counts(phase, known) for arm, known in zip(ARMS, histories or (None, None), strict=True)}
        for phase in PHASES
    }


def comparison_limits(match, exposure, excluded):
    """Limits on the narrower comparison of new material with equal recorded histories."""
    limits = []
    if match == "unknown":
        limits.append("inventory_unknown")
    elif match == "different":
        limits.append("inventory_mismatch")
    elif match == "declared_only":
        limits.append("declared_only")
    if exposure == "mixed":
        limits.append("asymmetric_exposure")
    elif exposure == "seen":
        limits.append("prior_exposure")
    if excluded:
        limits.append("incomplete_scores")
    return limits


def validate_plan(plan):
    require(plan["schema"] in ("venus.paired-review.v1", V2), "unsupported study")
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
    content = set()
    histories = exposure_lists(plan)
    for row in plan["assignments"]:
        require(token(row["id"]) and row["id"] not in assignments, "duplicate allocation")
        require(row["mode"] in MODES and token(row["block"]), "unknown mode or block")
        if histories is None:
            require(row["exposure"] in ("seen", "unseen", "unknown"), "unknown exposure")
        else:
            fingerprints = row["material_sha256"]
            require(
                set(fingerprints) == set(PHASES) and all(map(fingerprint, fingerprints.values())),
                "invalid test material digest",
            )
            paired = set(fingerprints.values())
            require(len(paired) == 2 and not paired & content, "repeated test content")
            content.update(paired)
            exposure = classify(paired, histories)
            require(row.get("exposure", exposure) == exposure, "exposure contradicts inventory")
            row = dict(row, exposure=exposure)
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
            if plan["schema"] == V2:
                require(
                    row[phase]["material_sha256"] == assignments[key]["material_sha256"][phase], "changed test material"
                )
        cost = row["requests"]
        require(type(cost) is int and 0 <= cost <= plan["common"]["request_limit"], "invalid cost")
        results[key] = row
    return results


def paired_effect(rows, keys):
    """Compute the difference in gains only on jointly scored observations."""
    eligible = [
        key
        for key in keys
        if all(key in rows[arm] and rows[arm][key][phase]["status"] in SCORED for arm in ARMS for phase in PHASES)
    ]
    transitions = {}
    gains, final = {}, {}
    for arm in ARMS:
        counts = Counter((rows[arm][key]["initial"]["status"], rows[arm][key]["final"]["status"]) for key in eligible)
        transitions[arm] = {f"{x}_to_{y}": counts[x, y] for x in sorted(SCORED) for y in sorted(SCORED)}
        gains[arm] = counts["fail", "pass"] - counts["pass", "fail"]
        final[arm] = counts["fail", "pass"] + counts["pass", "pass"]
    n = len(eligible)
    diff = gains["after"] - gains["before"]
    return {
        "pairs": n,
        "excluded": len(keys) - n,
        "transitions": transitions,
        "gain_count": gains,
        "gain_pp": {arm: 100 * gains[arm] / n if n else None for arm in ARMS},
        "final_difference_pp": 100 * (final["after"] - final["before"]) / n if n else None,
        "relative_without_after_gain": (diff > 0 and gains["after"] <= 0) if n else None,
        "difference_in_gains_pp": 100 * diff / n if n else None,
    }


def audit(plan, before, after):
    factor, assignments = validate_plan(plan)
    histories = exposure_lists(plan)
    match = inventory_match(histories)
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
                "scored_regressions": sum(
                    r["initial"]["status"] == "pass" and r["final"]["status"] == "fail" for r in observed
                ),
                "interruptions_after_pass": sum(
                    r["initial"]["status"] == "pass" and r["final"]["status"] not in SCORED for r in observed
                ),
            }
        complete = all(not stat["missing"] for stat in stats.values())
        diff = stats["after"]["gain_count"] - stats["before"]["gain_count"]
        scored = paired_effect(runs, keys)
        limits = comparison_limits(match, exposure, scored["excluded"])
        output.append(
            {
                "mode": mode,
                "exposure": exposure,
                "phase_exposure": phase_exposure(assignments, keys, histories),
                "comparison_limits": limits,
                "matched_unseen_difference_in_gains_pp": None if limits else scored["difference_in_gains_pp"],
                "allocated_per_arm": len(keys),
                "blocks": len({assignments[k]["block"] for k in keys}),
                "arms": stats,
                "delivery_difference_in_gains_pp": 100 * diff / len(keys) if complete else None,
                "scored_subset": scored,
                "difference_in_gains_pp": scored["difference_in_gains_pp"] if not scored["excluded"] else None,
            }
        )
    return {
        "schema": "venus.paired-review.summary.v2",
        "exposure_basis": "material_inventory" if plan["schema"] == V2 else "declared_only",
        "prior_inventory_match": match,
        "scope": plan["scope"],
        "plan_digest": digest(plan),
        "input_digests": [digest(before), digest(after)],
        "changed_factor": factor,
        "groups": output,
        "descriptive_only": True,
        "complete": all(g["delivery_difference_in_gains_pp"] is not None for g in output),
        "fully_scored": all(g["difference_in_gains_pp"] is not None for g in output),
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
