"""Executable software fixture for the longitudinal audit. No LLM calls.

Run from the repository root with PYTHONPATH=. and a new output directory.
The three handwritten rules exercise the evaluator, not agent evolution.
"""

from datetime import date
from pathlib import Path
from statistics import median

from scripts.rsi.evaluation.audit_series import SCHEMA, audit_series, validate_series
from scripts.rsi.evaluation.framework_history import digest, save

RULES = ("fixed", "latest", "majority")


def material(cell):
    return digest({"date_column": cell})


def workload():
    """A book uses either day/month or month/day. A correction can be inconsistent."""
    cases = {}
    for block, flips in [("consistent", ()), ("last-conflict", (2,)), ("first-two-conflict", (0, 1)), ("control", ())]:
        for day_first in (False, True):
            year = 2000 + len(cases)

            def sample(k, order, year=year):
                raw = f"{k:02d}/{k + 1:02d}/{year}"
                expected = date(year, k + 1, k) if order else date(year, k, k + 1)
                return raw, expected.isoformat()

            feedback = [] if block == "control" else [sample(k + 2, day_first ^ (k in flips)) for k in range(3)]
            cases[f"book-{year}"] = {
                "block": block,
                "initial": sample(1, day_first),
                "final": sample(6, day_first),
                "feedback": feedback,
            }
    return cases


def make_plan(cases):
    tasks = []
    for key, case in cases.items():
        tasks.append(
            {
                "id": key,
                "mode": "agent",
                "block": case["block"],
                "initial": key + "-a",
                "final": key + "-b",
                "material_sha256": {p: material(case[p][0]) for p in ("initial", "final")},
                "feedback_sha256": [material(row[0]) for row in case["feedback"]],
                "feedback_message_sha256": [digest(row) for row in case["feedback"]],
            }
        )
    return {
        "scope": "synthetic",
        "schema": SCHEMA,
        "common": {
            "rubric": "ISO calendar date",
            "rubric_sha256": digest("ISO date equality, v1"),
            "initial_state": "month-first",
            "model": "none",
            "provider": "offline",
            "harness": "python",
            "feedback_schedule": "ordered corrections v1",
            "request_limit": 1,
            "total_request_limit": 8,
        },
        "assignments": tasks,
        "versions": [
            {
                "id": rule,
                "parent": RULES[i - 1] if i else None,
                "prior_material_sha256": [],
                "configuration": {"policy": "read-date", "archive": "empty", "updater": rule},
            }
            for i, rule in enumerate(RULES)
        ],
    }


def predict(cell, feedback, rule):
    votes = [int(source[:2]) == date.fromisoformat(answer).day for source, answer in feedback]
    day_first = False
    if votes and rule == "latest":
        day_first = votes[-1]
    if votes and rule == "majority":
        day_first = bool(median(votes))
    first, second, year = cell.split("/")
    month, day = (second, first) if day_first else (first, second)
    return f"{year}-{month}-{day}"


def score(plan, version, cases):
    rows = []
    outputs = {}
    for task in plan["assignments"]:
        key = task["id"]
        case = cases[key]
        answers = {}
        observed = {"id": key, "requests": 0, "feedback_sha256": [], "feedback_message_sha256": []}
        for phase in ("initial", "final"):
            cell, answer = case[phase]
            feedback = case["feedback"] if phase == "final" else []
            observed["feedback_sha256"].extend(material(x) for x, _ in feedback)
            observed["feedback_message_sha256"].extend(digest(r) for r in feedback)
            answers[phase] = predict(cell, feedback, version["id"])
            observed[phase] = {
                "test": task[phase],
                "material_sha256": material(cell),
                "status": "pass" if answers[phase] == answer else "fail",
            }
        rows.append(observed)
        outputs[key] = answers
    return {
        "plan_digest": digest(plan),
        "version": version["id"],
        "configuration": version["configuration"],
        "common": plan["common"],
        "shared_requests": 0,
        "results": rows,
    }, outputs


def run(folder):
    folder.mkdir(parents=True, exist_ok=False)
    cases = workload()
    plan = make_plan(cases)
    validate_series(plan)
    save(folder / "plan.json", plan)
    save(folder / "scoring_inputs.json", cases)
    reports = []
    for version in plan["versions"]:
        report, outputs = score(plan, version, cases)
        save(folder / (version["id"] + ".json"), report)
        save(folder / (version["id"] + "-responses.json"), outputs)
        reports.append(report)
    save(folder / "summary.json", audit_series(plan, reports))


if __name__ == "__main__":
    import sys

    run(Path(sys.argv[1]))
