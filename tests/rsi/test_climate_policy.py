"""Synthetic forecasts exercising policy evolution without survey data."""

import json
from copy import deepcopy

import numpy as np
import pytest

from agent.scientist.climate.forecast import MAX_STEPS, NORMAL, OPS, Forecast
from agent.scientist.climate.policy import LEARNERS, POOL, PROBES, adapt, advance, construct, founder, tape


def _history(level=31.0):
    # Calibration rewards upward corrections. The final decade can contradict them.
    years = np.tile(np.arange(50.0)[:, None], (1, 12))
    years[40:] = level
    return years


def _draws():
    # Distinct upward corrections using the last three years, with no pre-existing rule.
    draws = np.zeros((POOL, 12))
    draws[:, 3] = 0.05
    draws[:, 4] = 0.01
    draws[:, 5] = np.linspace(0.45, 0.95, POOL)
    return draws


def _programs(trial):
    return [c["program"] for c in trial["candidates"]]


def test_forecast_program_and_monthly_error_units():
    years = _history()
    window = Forecast("temp", years[:30])
    np.testing.assert_allclose(window.predict([]), 24.5)
    np.testing.assert_allclose(window.predict(NORMAL), 14.5)
    np.testing.assert_allclose(window.predict([["trend", 30, 1.0]]), years[30:40].mean(axis=0))
    np.testing.assert_allclose(window.predict([*NORMAL, ["rescale", 10, -1.0]]), 34.5)
    for task, floor in (("temp", 1.0), ("rain", 0.1)):
        flat = Forecast(task, np.zeros((30, 12)))
        error = [floor, 100.0] + [0.0] * 10
        assert flat.loss(error, np.zeros((10, 12))) == pytest.approx((1 + 5) / 12)
    rain = Forecast("rain", years[:30][::-1])
    assert rain.predict([["trend", 30, 1.0]]) == [0.0] * 12


def test_invalid_windows_tasks_and_learning_arms():
    p, years, draws = founder(), _history(), _draws()
    with pytest.raises(ValueError):
        Forecast("wind", years[:30])
    with pytest.raises(ValueError):
        Forecast("temp", years[:29])
    with pytest.raises(ValueError):
        Forecast("temp", years[:30]).loss(None, years[:11])
    with pytest.raises(ValueError):
        adapt(p, "temp", years, draws)
    with pytest.raises(ValueError):
        advance("adaptive", p, "temp", years[:49], draws, 0)
    with pytest.raises(ValueError):
        advance("invalid", p, "temp", years, draws, 0)


@pytest.mark.parametrize(
    "instruction",
    [
        ["eval", 10, 1.0],
        ["rescale", 11, 1.0],
        ["mean", 2, 1.0],
        ["mean", 31, 1.0],
        ["median", 4.0, 1.0],
        ["mean", 5, True],
        ["trend", 10, 1.6],
        ["decay", 3, np.nan],
        ["pool", 5, np.inf],
    ],
)
def test_invalid_forecast_instructions(instruction):
    with pytest.raises(ValueError):
        Forecast("temp", _history()[:30]).predict([instruction])


@pytest.mark.parametrize("prediction", [None, [0.0] * 11, [0.0] * 13, [np.nan] * 12, [np.inf] * 12])
def test_failed_predictions_retain_maximum_loss(prediction):
    years = _history()
    window = Forecast("temp", years[:30])
    assert window.loss(prediction, years[30:40]) == 5.0


@pytest.mark.parametrize("bad_year", [0, 35, 48])
def test_incomplete_history_cannot_train_and_preserves_all_probes(bad_year):
    years = _history()
    years[bad_year, 0] = np.nan
    child, trial = advance("adaptive", founder(), "temp", years, _draws(), 0)
    assert child == founder()
    assert trial["valid"] is (bad_year >= 40)
    assert trial["transfer_valid"] is (bad_year < 10)
    if bad_year < 40:
        assert trial["chosen"] is None
    assert len(trial["probes"]) == PROBES
    for i in trial["probes"]:
        row = trial["candidates"][i]
        assert not row["learned_from"]
        assert row["calibration_loss" if bad_year < 40 else "transfer_loss"] == 5.0
    json.dumps(trial, allow_nan=False)


def test_matched_tape_and_unseen_programs():
    draws = tape("01", "temp", 1)
    assert draws.shape == (12, 12)
    np.testing.assert_array_equal(draws, tape("01", "temp", 1))
    for other in (tape("02", "temp", 1), tape("01", "rain", 1), tape("01", "temp", 2)):
        assert not np.array_equal(draws, other)
    generator = founder()["generator"]
    assert construct(generator, draws) == construct(generator, draws.copy())
    programs = [item["program"] for item in construct(generator, draws)]
    assert len({json.dumps(program) for program in programs}) > len(OPS)
    changed = draws.copy()
    changed[0, 5] *= 0.5
    altered = construct(generator, changed)
    assert altered[0]["program"] not in programs
    assert [c["program"] for c in altered[1:]] == programs[1:]


@pytest.mark.parametrize("value", [1.0, -0.01, np.inf, np.nan])
def test_invalid_proposal_tape(value):
    draws = _draws()
    draws[-1, -1] = value
    with pytest.raises(ValueError):
        construct(founder()["generator"], draws)


@pytest.mark.parametrize("shape", [(11, 12), (13, 12), (12, 11), (12, 13), (144,)])
def test_fixed_random_tape_shape(shape):
    with pytest.raises(ValueError):
        adapt(founder(), "temp", _history()[:40], np.zeros(shape))


def test_policy_and_decision_records_do_not_share_mutable_rules():
    child, trial = advance("adaptive", founder(), "temp", _history(), _draws(), 0)
    snapshot = deepcopy(child)
    index = child["generator"]["productions"][0]["source"][1]
    trial["candidates"][index]["program"][0][1] = 29
    next_trial = construct(child["generator"], _draws())
    next_trial[0]["origin"][0] = 999
    next_trial[0]["program"][0][1] = 28
    assert child == snapshot


def test_failure_reverses_a_correction_and_creates_expandable_productions():
    p = founder()
    child, trial = advance("adaptive", p, "temp", _history(), _draws(), 7)
    assert p == founder()
    probes = [trial["candidates"][i] for i in trial["probes"]]
    assert all(c["failed"] and c["realized_gain"] < 0 and c["learned_from"] for c in probes)
    gen = child["generator"]
    rules = gen["productions"]
    assert gen["credit"][OPS.index("mean")] < 0
    assert 0 < len(rules) <= 2
    assert any(trial["candidates"][r["source"][1]]["status"] == "rejected" for r in rules)
    for rule in rules:
        episode, index = rule["source"]
        assert episode == 7 and index in trial["probes"]
        assert rule["from_failure"] and rule["factor"] < 0 and rule["weight"] > 0
        assert rule["prefix"] == trial["candidates"][index]["program"]
    saved = deepcopy(child)
    expanded = construct(gen, _draws())
    assert saved == child
    for candidate in expanded:
        rule = next(r for r in rules if r["source"] == candidate["origin"])
        steps = candidate["program"]
        assert steps[0][1] != rule["prefix"][0][1]
        assert steps[-2] == ["rescale", 10, rule["factor"]]
        assert steps[-1][0] in OPS and steps not in _programs(trial)
        assert Forecast("temp", _history()[:30]).predict(steps) is not None


def test_held_forward_evidence_can_change_only_subsequent_decisions():
    p, draws = founder(), _draws()
    negative, failed = advance("adaptive", p, "temp", _history(31), draws, 1)
    positive, passed = advance("adaptive", p, "temp", _history(41), draws, 1)
    program, initial = adapt(p, "temp", _history()[:40], draws)
    assert negative != positive and p == founder()
    assert failed["chosen"] == passed["chosen"] == initial["chosen"]
    assert program and initial["probes"] == failed["probes"] == passed["probes"]
    for trial in (failed, passed):
        for i, original in enumerate(initial["candidates"]):
            assert {key: trial["candidates"][i][key] for key in original} == original
    for i in failed["probes"]:
        assert failed["candidates"][i]["failed"]
        assert not passed["candidates"][i]["failed"]
    success_only, _ = advance("success", p, "temp", _history(41), draws, 1)
    assert success_only == positive


def test_frozen_and_success_only_controls_and_component_isolation():
    p, years, draws = founder(), _history(), _draws()
    adaptive, reference = advance("adaptive", p, "temp", years, draws, 0)
    for arm in ("success", "frozen", "generator", "explorer", "judge"):
        child, trial = advance(arm, p, "temp", years, draws, 0)
        assert trial["probes"] == reference["probes"] and trial["chosen"] == reference["chosen"]
        for part in p:
            assert child[part] == (adaptive[part] if part == arm else p[part])
            if part == arm:
                assert child[part] != p[part]
        for i in trial["probes"]:
            assert trial["candidates"][i]["learned_from"] is (arm in p)
    frozen, _ = advance("frozen", p, "temp", _history(41), draws, 1)
    assert frozen == founder()
    assert adapt(frozen, "temp", years[:40], draws) == adapt(p, "temp", years[:40], draws)


def test_explorer_and_judge_change_behavior_on_identical_adaptation_inputs():
    p, years, draws = founder(), _history(), _draws()
    explorer, _ = advance("explorer", p, "temp", years, draws, 0)
    judge, _ = advance("judge", p, "temp", years, draws, 0)
    program, baseline = adapt(p, "temp", years[:40], draws)
    _, selected = adapt(explorer, "temp", years[:40], draws)
    updated, scored = adapt(judge, "temp", years[:40], draws)
    assert _programs(baseline) == _programs(selected) == _programs(scored)
    assert set(selected["probes"]) != set(baseline["probes"])
    assert selected["coefficients"] == baseline["coefficients"]
    assert scored["probes"] == baseline["probes"]
    assert scored["coefficients"] != baseline["coefficients"]
    assert program and updated == [] and scored["chosen"] is None


def test_fixed_budget_under_repeated_expansion():
    years = _history()
    window = Forecast("temp", years[:30])
    assert (POOL, PROBES, MAX_STEPS) == (12, 6, 10)
    with pytest.raises(ValueError):
        window.predict(NORMAL * (MAX_STEPS + 1))
    for arm in LEARNERS:
        p = founder()
        for step in range(6):
            p, trial = advance(arm, p, "temp", years, tape("01", "temp", step), step)
            assert len(p["generator"]["productions"]) <= 8
            assert len(trial["candidates"]) == POOL
            assert len(trial["probes"]) == len(set(trial["probes"])) == PROBES
            for i, row in enumerate(trial["candidates"]):
                assert 1 <= len(row["program"]) <= MAX_STEPS
                if i in trial["probes"]:
                    assert row["status"] == ("selected" if i == trial["chosen"] else "rejected")
                    assert "transfer_loss" in row and "calibration_loss" in row
                else:
                    assert row["status"] == "unprobed"
                    assert "transfer_loss" not in row and "calibration_loss" not in row
            json.dumps([p, trial], allow_nan=False)
