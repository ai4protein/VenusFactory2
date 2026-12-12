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
    assert group["allocated_per_arm"] == 2 and group["delivery_difference_in_gains_pp"] == -50
    assert group["difference_in_gains_pp"] is None
    assert group["scored_subset"]["pairs"] == 1
    assert group["scored_subset"]["difference_in_gains_pp"] == -100
    assert output["complete"] and not output["fully_scored"]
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
    plan, _, _ = records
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


@pytest.mark.parametrize("status", ["limited", "error", "exhausted", "abstain"])
def test_recovery_is_delivery_only(records, status):
    plan, before, after = records
    before["results"][2]["initial"]["status"] = "pass"
    after["results"][2]["initial"]["status"] = status
    row = next(g for g in audit(plan, before, after)["groups"] if g["exposure"] == "seen")
    assert row["delivery_difference_in_gains_pp"] == 100
    assert row["difference_in_gains_pp"] is None
    assert row["scored_subset"]["pairs"] == 0
    assert row["scored_subset"]["difference_in_gains_pp"] is None


def test_lost_delivery_breakdown(records):
    plan, before, after = records
    for i, status in enumerate(("fail", "limited")):
        after["results"][i]["initial"]["status"] = "pass"
        after["results"][i]["final"]["status"] = status
    result = audit(plan, before, after)
    assert result["exposure_basis"] == "declared_only"
    row = next(g for g in result["groups"] if g["mode"] == "agent" and g["exposure"] == "unseen")
    arm = row["arms"]["after"]
    assert arm["lost_passes"] == 2 and arm["scored_regressions"] == arm["interruptions_after_pass"] == 1


def sealed(records):
    plan, before, after = records
    plan["schema"] = "venus.paired-review.v2"
    plan["prior_material_sha256"] = {"before": [], "after": []}
    plan["common"]["rubric_sha256"] = digest("fixed spreadsheet rubric")
    for i, row in enumerate(plan["assignments"]):
        del row["exposure"]
        row["material_sha256"] = {k: digest(row[k]) for k in ("initial", "final")}
        for report in (before, after):
            for phase, value in row["material_sha256"].items():
                report["results"][i][phase]["material_sha256"] = value
    for report in (before, after):
        report["plan_digest"] = digest(plan)
        report["common"] = deepcopy(plan["common"])
    return plan, before, after


@pytest.mark.parametrize(
    "prior,expected",
    [
        ({"before": [], "after": []}, "unseen"),
        ({"before": None, "after": []}, "unknown"),
        ({"before": [], "after": [digest("initial-0")]}, "mixed"),
        ({"before": [digest("initial-0")], "after": [digest("initial-0")]}, "seen"),
    ],
)
def test_material_history_drives_exposure(records, prior, expected):
    plan, before, after = sealed(records)
    plan["prior_material_sha256"] = prior
    before["plan_digest"] = after["plan_digest"] = digest(plan)
    outcome = audit(plan, before, after)
    assert outcome["exposure_basis"] == "material_inventory"
    assert outcome["fully_scored"]
    assert validate_plan(plan)[1]["0"]["exposure"] == expected


def test_relabelled_and_substituted_content(records):
    plan, before, after = sealed(records)
    after["results"][0]["initial"]["material_sha256"] = digest("different table")
    with pytest.raises(ValueError, match="changed test material"):
        audit(plan, before, after)
    plan["assignments"][0]["material_sha256"]["initial"] = digest("final-2")
    with pytest.raises(ValueError, match="repeated test content"):
        validate_plan(plan)


def test_unsupported_unseen_label(records):
    plan, _, _ = sealed(records)
    plan["prior_material_sha256"]["before"] = None
    plan["assignments"][0]["exposure"] = "unseen"
    with pytest.raises(ValueError, match="inventory"):
        validate_plan(plan)


def one_table_pair(records, prior):
    plan, before, after = sealed(records)
    plan["prior_material_sha256"] = prior
    plan["assignments"] = plan["assignments"][:1]
    for report in (before, after):
        report["plan_digest"] = digest(plan)
        report["results"] = report["results"][:1]
    return plan, before, after


def test_opposite_stages_exposed_cannot_count_as_matched(records):
    prior = {"before": [digest("initial-0")], "after": [digest("final-0")]}
    plan, before, after = one_table_pair(records, prior)
    before["results"][0]["initial"]["status"] = "pass"
    before["results"][0]["final"]["status"] = "fail"
    summary = audit(plan, before, after)
    group = summary["groups"][0]
    assert summary["fully_scored"] and summary["prior_inventory_match"] == "different"
    assert group["exposure"] == "mixed"
    assert group["phase_exposure"]["initial"]["before"]["seen"] == 1
    assert group["phase_exposure"]["initial"]["after"]["unseen"] == 1
    assert group["phase_exposure"]["final"]["before"]["unseen"] == 1
    assert group["phase_exposure"]["final"]["after"]["seen"] == 1
    assert group["difference_in_gains_pp"] == 200
    assert group["matched_unseen_difference_in_gains_pp"] is None
    assert group["comparison_limits"] == ["inventory_mismatch", "asymmetric_exposure"]


@pytest.mark.parametrize(
    "prior, match, exposure, limits",
    [
        ({"before": [digest("other")], "after": []}, "different", "unseen", ["inventory_mismatch"]),
        ({"before": None, "after": []}, "unknown", "unknown", ["inventory_unknown"]),
        ({"before": [digest("final-0")], "after": [digest("final-0")]}, "equal", "seen", ["prior_exposure"]),
        ({"before": [digest("a"), digest("b")], "after": [digest("b"), digest("a")]}, "equal", "unseen", []),
    ],
)
def test_matched_unseen_requires_equal_known_inventory(records, prior, match, exposure, limits):
    plan, before, after = one_table_pair(records, prior)
    before["results"][0]["final"]["status"] = "fail"
    summary = audit(plan, before, after)
    group = summary["groups"][0]
    assert summary["prior_inventory_match"] == match
    assert group["exposure"] == exposure
    assert group["comparison_limits"] == limits
    assert group["matched_unseen_difference_in_gains_pp"] == (None if limits else 100)
    assert group["scored_subset"]["relative_without_after_gain"] is False
    assert group["scored_subset"]["final_difference_pp"] == 100
    if match == "unknown":
        assert group["phase_exposure"]["initial"]["before"]["unknown"] == 1
        assert group["phase_exposure"]["initial"]["after"]["unseen"] == 1


def test_losing_a_pass_in_reference_is_not_a_gain_in_successor(records):
    plan, before, after = one_table_pair(records, {"before": [], "after": []})
    before["results"][0]["initial"]["status"] = "pass"
    for report in (before, after):
        report["results"][0]["final"]["status"] = "fail"
    group = audit(plan, before, after)["groups"][0]
    scored = group["scored_subset"]
    assert group["matched_unseen_difference_in_gains_pp"] == 100
    assert scored["relative_without_after_gain"] is True
    assert scored["final_difference_pp"] == 0
    assert scored["gain_pp"] == {"before": -100, "after": 0}
    assert scored["transitions"]["before"]["pass_to_fail"] == 1
    assert scored["transitions"]["after"]["fail_to_fail"] == 1
    assert scored["transitions"]["after"]["fail_to_pass"] == 0


@pytest.mark.parametrize("missing", [True, False])
def test_unavailable_assessment_has_no_relative_gain_label(records, missing):
    plan, before, after = one_table_pair(records, {"before": [], "after": []})
    if missing:
        after["results"].clear()
    else:
        after["results"][0]["initial"]["status"] = "error"
    group = audit(plan, before, after)["groups"][0]
    assert group["comparison_limits"] == ["incomplete_scores"]
    assert group["matched_unseen_difference_in_gains_pp"] is None
    assert group["scored_subset"]["relative_without_after_gain"] is None
    assert group["scored_subset"]["final_difference_pp"] is None
    assert group["scored_subset"]["gain_pp"] == {"before": None, "after": None}
    assert group["phase_exposure"]["initial"]["after"]["unseen"] == 1


def test_declared_unseen_without_inventories_is_descriptive_only(records):
    summary = audit(*records)
    group = next(g for g in summary["groups"] if g["exposure"] == "unseen")
    assert summary["prior_inventory_match"] == "declared_only"
    assert group["comparison_limits"] == ["declared_only"]
    assert group["matched_unseen_difference_in_gains_pp"] is None
    assert group["phase_exposure"]["initial"]["before"]["unknown"] == group["allocated_per_arm"]
    assert group["difference_in_gains_pp"] == 0
