"""Non-biological fixtures for a two-phase comparison of spreadsheet QA systems."""

from copy import deepcopy

import pytest
from scripts.rsi.evaluation.audit_learning import audit, digest, validate_plan


@pytest.fixture
def records():
    fixed = {
        "rubric": "v1",
        "model": "test",
        "provider": "offline",
        "harness": "mock",
        "feedback_schedule": "same",
        "initial_state": "common",
        "request_limit": 20,
    }
    earlier = {"archive": "static", "policy": "static", "updater": "old"}
    plan = {
        "schema": "venus.paired-review.v1",
        "scope": "synthetic",
        "common": fixed,
        "arms": {"before": earlier, "after": dict(earlier, updater="new")},
        "assignments": [
            {
                "id": str(i),
                "block": "table",
                "mode": mode,
                "exposure": exposure,
                "initial": f"initial-{i}",
                "final": f"final-{i}",
            }
            for i, (mode, exposure) in enumerate(
                [
                    ("agent", "unseen"),
                    ("agent", "unseen"),
                    ("agent", "seen"),
                    ("scientist", "unknown"),
                    ("researcher", "unseen"),
                ]
            )
        ],
    }

    def report(arm):
        return {
            "plan_digest": digest(plan),
            "arm": arm,
            "common": deepcopy(fixed),
            "configuration": deepcopy(plan["arms"][arm]),
            "results": [
                {
                    "id": row["id"],
                    "initial": {"test": row["initial"], "status": "fail"},
                    "final": {"test": row["final"], "status": "pass"},
                    "requests": 3,
                }
                for row in plan["assignments"]
            ],
        }

    return plan, report("before"), report("after")


def test_higher_final_score_can_coexist_with_lower_gain(records):
    plan, before, after = records
    before["results"][0]["final"]["status"] = "limited"
    for row in after["results"][:2]:
        row["initial"]["status"] = "pass"
    output = audit(plan, before, after)
    group = next(g for g in output["groups"] if g["mode"] == "agent" and g["exposure"] == "unseen")
    assert group["allocated_per_arm"] == 2 and group["difference_in_gains_pp"] == -50
    assert group["arms"]["before"]["outcomes"]["final"]["limited"] == 1
    assert group["arms"]["before"]["recorded_requests"] == 6
    assert output["changed_factor"] == "updater"
    assert output["descriptive_only"] and output["scope"] == "synthetic"
    assert {g["exposure"] for g in output["groups"]} == {"unseen", "seen", "unknown"}


def test_incomplete_outcome_does_not_impute_zero_gain(records):
    plan, before, after = records
    after["results"].pop()
    summary = audit(plan, before, after)
    assert not summary["complete"]
    group = next(g for g in summary["groups"] if g["mode"] == "researcher")
    assert group["difference_in_gains_pp"] is None
    assert group["arms"]["after"]["missing"] == 1
    assert group["allocated_per_arm"] == 1


@pytest.mark.parametrize(
    "key", ["rubric", "initial_state", "model", "provider", "harness", "request_limit", "feedback_schedule"]
)
def test_changing_control_invalidates_pair(records, key):
    plan, before, after = records
    after["common"][key] = "changed"
    with pytest.raises(ValueError, match="controls"):
        audit(plan, before, after)


@pytest.mark.parametrize("cost", [True, -1, 21, 2.5])
def test_invalid_resource_observation(records, cost):
    plan, before, after = records
    before["results"][0]["requests"] = cost
    with pytest.raises(ValueError, match="cost"):
        audit(plan, before, after)


def test_no_substitution_or_duplicate_results(records):
    plan, before, after = records
    before["results"].append(before["results"][0])
    with pytest.raises(ValueError, match="allocation"):
        audit(plan, before, after)
    before["results"].pop()
    after["results"][1]["final"]["test"] = "other"
    with pytest.raises(ValueError, match="substituted"):
        audit(plan, before, after)


def test_mixed_interventions_and_repeated_material_rejected(records):
    plan, before, after = records
    plan["arms"]["after"]["archive"] = "new"
    with pytest.raises(ValueError, match="one factor"):
        validate_plan(plan)
    plan["arms"]["after"]["archive"] = "static"
    plan["assignments"][1]["final"] = "initial-0"
    with pytest.raises(ValueError, match="repeated"):
        validate_plan(plan)


def test_plan_digest_detects_relabelled_exposure(records):
    plan, before, after = records
    plan["assignments"][-1]["exposure"] = "unknown"
    with pytest.raises(ValueError, match="plan"):
        audit(plan, before, after)
