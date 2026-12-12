"""Software regression tests with externally scored date conversions only."""

from copy import deepcopy

import pytest
from learning_series_example import RULES, make_plan, run, score, workload
from scripts.rsi.evaluation.audit_series import audit_series, digest, read, validate_series


def study():
    cases = workload()
    plan = make_plan(cases)
    return plan, [score(plan, v, cases)[0] for v in plan["versions"]]


def bind(plan, reports):
    for row, v in zip(reports, plan["versions"], strict=True):
        row["plan_digest"] = digest(plan)
        row["configuration"] = v["configuration"]


def first(data):
    return next(g for g in data["groups"] if g["panel"] == "feedback" and g["exposure"] == "unseen")


def test_recompute_feedback_and_control(tmp_path):
    folder = tmp_path / "receipt"
    run(folder)
    plan = read(folder / "plan.json")
    reports = [read(folder / (v + ".json")) for v in RULES]
    result = audit_series(plan, reports)
    assert result == read(folder / "summary.json")
    assert result["complete"] and result["fully_scored"] and result["feedback_complete"]
    with pytest.raises(FileExistsError):
        run(folder)
    fb = first(result)
    assert fb["assigned"] == fb["common_scored"] == 6
    assert not fb["updater_comparison_limits"]
    a, b, c = fb["contrasts"]
    assert [(x["before"], x["after"]) for x in (a, b, c)] == [
        (RULES[0], RULES[1]),
        (RULES[1], RULES[2]),
        (RULES[0], RULES[2]),
    ]
    assert a["matched_updater_difference_pp"] + b["matched_updater_difference_pp"] == pytest.approx(
        c["matched_updater_difference_pp"]
    )
    assert b["matched_updater_difference_pp"] == 0
    assert b["by_block"]["last-conflict"]["difference_pp"] > 0
    assert b["by_block"]["first-two-conflict"]["difference_pp"] < 0
    control = next(g for g in result["groups"] if g["panel"] == "no_feedback")
    assert control["updater_comparison_limits"] == ["no_feedback_control"]
    assert all(
        x["matched_updater_difference_pp"] is None and x["all_assigned_equal_block_difference_pp"] == 0
        for x in control["contrasts"]
    )


@pytest.mark.parametrize(
    "bad", ["parent", "config", "id", "two_factors", "short", "assessment", "feedback", "messages"]
)
def test_bad_series(bad):
    p, _ = study()
    a, b, c = p["versions"]
    if bad == "parent":
        c["parent"] = a["id"]
    if bad == "config":
        c["configuration"] = deepcopy(a["configuration"])
    if bad == "id":
        c["id"] = b["id"]
    if bad == "short":
        p["versions"].pop()
    if bad == "two_factors":
        c["configuration"] = dict(b["configuration"], policy="switched")
    if bad == "assessment":
        p["assignments"][2]["material_sha256"]["final"] = p["assignments"][0]["material_sha256"]["initial"]
    if bad == "feedback":
        p["assignments"][1]["feedback_sha256"][0] = p["assignments"][-1]["material_sha256"]["final"]
    if bad == "messages":
        p["assignments"][1]["feedback_message_sha256"].pop()
    with pytest.raises(ValueError):
        validate_series(p)


@pytest.mark.parametrize(
    "bad", ["order", "cost", "total", "shared", "feedback", "message", "overlap", "digest", "settings", "extra"]
)
def test_changed_reports_rejected(bad):
    p, r = study()
    middle = r[1]
    row = middle["results"][0]
    if bad == "order":
        r.reverse()
    if bad == "extra":
        r.append(deepcopy(middle))
    if bad == "cost":
        row["requests"] = 2
    if bad == "total":
        row["requests"] = 1
        middle["shared_requests"] = 8
    if bad == "shared":
        middle["shared_requests"] = False
    if bad == "feedback":
        row["feedback_sha256"].reverse()
    if bad == "message":
        row["feedback_message_sha256"][0] = digest("changed correction")
    if bad == "overlap":
        middle["results"].append(row.copy())
    if bad == "digest":
        middle["plan_digest"] = digest("substituted plan")
    if bad == "settings":
        middle["common"] = dict(middle["common"], model="m")
    with pytest.raises(ValueError):
        audit_series(p, r)


def test_missing_version_cost_limits_other_panel():
    p, r = study()
    r[1]["results"].pop()
    result = audit_series(p, r)
    assert not result["complete"] and not result["fully_scored"]
    fb = first(result)
    assert "incomplete_version_cost" in fb["updater_comparison_limits"]
    assert fb["common_scored"] == 6
    assert all(c["matched_updater_difference_pp"] is None for c in fb["contrasts"])


@pytest.mark.parametrize("event", ["limited", "error", "abstain", "exhausted", "short"])
def test_common_population_even_when_only_middle_version_lost(event):
    p, r = study()
    row = r[1]["results"][1]
    if event == "short":
        row["feedback_sha256"].pop()
        row["feedback_message_sha256"].pop()
    else:
        row["final"]["status"] = event
    data = audit_series(p, r)
    fb = first(data)
    assert data["complete"]
    assert data["fully_scored"] == (event == "short")
    assert data["feedback_complete"] == (event != "short")
    assert data["costs"]["latest"]["short_feedback"] == int(event == "short")
    assert fb["common_scored"] == 5
    for contrast in fb["contrasts"]:
        assert contrast["jointly_scored"]["pairs"] == 5
        assert contrast["jointly_scored"]["excluded"] == 1
        assert contrast["matched_updater_difference_pp"] is None


@pytest.mark.parametrize("prior", ["different", "unknown", "seen"])
def test_check_prior_in_every_version(prior):
    p, r = study()
    if prior == "unknown":
        p["versions"][1]["prior_material_sha256"] = None
    if prior == "different":
        p["versions"][1]["prior_material_sha256"] = [digest("old record")]
    if prior == "seen":
        for v in p["versions"]:
            v["prior_material_sha256"] = [p["assignments"][0]["material_sha256"]["initial"]]
    bind(p, r)
    groups = audit_series(p, r)["groups"]
    limits = {f for g in groups for f in g["updater_comparison_limits"]}
    assert {"different": "inventory_mismatch", "unknown": "inventory_unknown", "seen": "prior_exposure"}[
        prior
    ] in limits
    assert sum(g["assigned"] for g in groups) == 8
    assert all(
        c["matched_updater_difference_pp"] is None
        for g in groups
        if g["updater_comparison_limits"]
        for c in g["contrasts"]
    )


@pytest.mark.parametrize("factor", ["archive", "policy"])
def test_non_updater_never_reported_as_updater(factor):
    p, r = study()
    for v in p["versions"]:
        v["configuration"][factor] = v["id"]
        v["configuration"]["updater"] = "locked"
    bind(p, r)
    data = audit_series(p, r)
    assert data["changed_factor"] == factor
    assert "not_an_updater_comparison" in first(data)["updater_comparison_limits"]
    assert all(c["matched_updater_difference_pp"] is None for g in data["groups"] for c in g["contrasts"])


def test_equal_block_decline_separate_from_assignment_mean():
    p, r = study()
    for i, row in enumerate(p["assignments"]):
        row["block"] = "one" if i == 0 else "others"
    for report in r:
        for row in report["results"]:
            row["initial"]["status"] = row["final"]["status"] = "fail"
    r[0]["results"][0]["initial"]["status"] = "pass"
    r[1]["results"][1]["initial"]["status"] = "pass"
    bind(p, r)
    comparison = first(audit_series(p, r))["contrasts"][0]
    assert comparison["jointly_scored"]["difference_in_gains_pp"] == 0
    assert comparison["matched_updater_difference_pp"] == 40
    assert comparison["equal_block_gain_pp"] == {"before": -50, "after": -10}
    assert comparison["relative_without_after_gain_equal_block"]
