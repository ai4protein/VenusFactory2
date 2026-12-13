"""Synthetic state and region scores for the paired climate comparisons."""

import json

import numpy as np
import pytest

from agent.scientist.climate.inference import ARMS, summarize


def _rows(steps=(0, 1, 3, 6, 10)):
    rows = []
    for i in range(9):
        for task, scale in (("temp", 1), ("rain", 3)):
            x = (i + 1) * scale / 128
            loss = {arm: [4.0] * 5 for arm in ARMS}
            loss["adaptive"] = [4 - k * x for k in steps]
            for k, name in enumerate(("success", "generator", "explorer", "judge"), 1):
                loss[name][-1] -= k * x
            loss["normal"] = [5] * 5
            loss["base"] = [0] * 5
            rows.append({"state": str(i), "region": f"region{i}", "task": task, "loss": loss})
    return rows


def test_all_nine_paired_region_contrasts_and_intervals():
    rows = _rows()
    result = summarize(rows)
    assert result == summarize(rows[::-1])
    json.dumps(result, allow_nan=False)
    assert result["states"] == 9
    assert result["regions"] == [f"region{i}" for i in range(9)]
    assert result["sustained_supported"] is True
    settings = result["bootstrap"]
    assert settings["paired"] and settings["replacement"] and settings["unit"] == "region"
    assert settings["seed"] == 20261214 and settings["resamples"] == 50_000
    assert settings["regions_per_draw"] == settings["family_size"] == 9
    limits = [0.05 / 18, 1 - 0.05 / 18]
    assert settings["quantiles"] == pytest.approx(limits)
    x = np.arange(1, 10) / 64
    samples = np.random.default_rng(20261214).choice(x, size=(50_000, 9), replace=True).mean(axis=1)
    interval = np.quantile(samples, limits, method="linear")
    factors = {
        "g1_minus_g0": 1,
        "g2_minus_g1": 2,
        "g3_minus_g2": 3,
        "g4_minus_g3": 4,
        "g4_minus_g0": 10,
        "success_minus_adaptive": 9,
        "generator_minus_adaptive": 8,
        "explorer_minus_adaptive": 7,
        "judge_minus_adaptive": 6,
    }
    assert result["contrasts"].keys() == factors.keys()
    for name, scale in factors.items():
        contrast = result["contrasts"][name]
        assert contrast["estimate"] == pytest.approx(scale * x.mean())
        assert contrast["sd"] == pytest.approx(scale * x.std(ddof=1))
        assert [contrast["lower"], contrast["upper"]] == pytest.approx(scale * interval)
        assert contrast["positive"] and not contrast["degenerate"]


def test_equal_task_state_and_region_weights():
    rows = _rows()
    for task in ("temp", "rain"):
        rows.append({"region": "region0", "state": "extra", "task": task, "loss": {a: [4] * 5 for a in ARMS}})
    result = summarize(rows)
    assert result["states"] == 10
    # Region 0 has two states but gets the same total weight as every other region.
    mean_step = (0.5 + sum(range(2, 10))) / (9 * 128)
    steps = np.array([0, 1, 3, 6, 10]) * mean_step
    assert result["by_task"]["temp"]["adaptive"] == pytest.approx(4 - steps)
    assert result["by_task"]["rain"]["adaptive"] == pytest.approx(4 - 3 * steps)
    assert result["means"]["adaptive"] == pytest.approx(4 - 2 * steps)
    assert result["contrasts"]["g4_minus_g0"]["estimate"] == pytest.approx(20 * mean_step)


@pytest.mark.parametrize("steps", [(0, 1, 1, 3, 8), (0, 1, 0, 3, 8)])
def test_plateau_or_loss_blocks_positive_endpoint(steps):
    result = summarize(_rows(steps))
    assert result["contrasts"]["g4_minus_g0"]["positive"]
    assert not result["contrasts"]["g2_minus_g1"]["positive"]
    assert not result["sustained_supported"]


def test_exactly_identical_increment_is_degenerate():
    rows = _rows()
    for row in rows:
        row["loss"]["adaptive"] = [4 - 0.1 * g for g in range(5)]
    result = summarize(rows)
    first = result["contrasts"]["g1_minus_g0"]
    assert first["lower"] > 0 and first["degenerate"] and not first["positive"]
    assert not result["sustained_supported"]


def test_identical_endpoint_vetoes_four_varying_increments():
    rows = _rows()
    for row in rows:
        row["loss"]["adaptive"][-1] = 2
    result = summarize(rows)
    assert all(result["contrasts"][f"g{g}_minus_g{g - 1}"]["positive"] for g in range(1, 5))
    assert result["contrasts"]["g4_minus_g0"]["degenerate"]
    assert not result["sustained_supported"]


def test_nonzero_mean_with_zero_lower_bound():
    rows = _rows()
    for row in rows[2:]:
        row["loss"]["adaptive"][1] = 4
    result = summarize(rows)
    first = result["contrasts"]["g1_minus_g0"]
    assert first["estimate"] > 0 and first["lower"] == 0
    assert not first["degenerate"] and not result["sustained_supported"]


def test_secondary_control_is_outside_the_decision_rule():
    rows = _rows()
    for row in rows:
        row["loss"]["judge"] = row["loss"]["adaptive"].copy()
    result = summarize(rows)
    assert not result["contrasts"]["judge_minus_adaptive"]["positive"]
    assert result["sustained_supported"]


@pytest.mark.parametrize("value", [np.nan, np.inf, -np.inf, -1, 5.001, True, np.bool_(False), "3.0", [], None])
def test_invalid_loss(value):
    rows = _rows()
    rows[3]["loss"]["explorer"][3] = value
    with pytest.raises(ValueError):
        summarize(rows)


def test_coverage_and_pairing_fail_closed():
    rows = _rows()
    for bad in (None, tuple(rows), [], rows[2:], rows[1:], rows + [rows[0]]):
        with pytest.raises(ValueError):
            summarize(bad)
    for fields in (
        {"extra": 0},
        {"state": ""},
        {"region": " "},
        {"state": "1"},
        {"task": "rain"},
        {"task": []},
        {"loss": {}},
        {"loss": dict(rows[0]["loss"], extra=[4] * 5)},
        {"loss": dict(rows[0]["loss"], generator=[4] * 4)},
        {"loss": dict(rows[0]["loss"], adaptive=(4,) * 5)},
    ):
        with pytest.raises(ValueError):
            summarize([dict(rows[0], **fields), *rows[1:]])
    with pytest.raises(ValueError):
        summarize(rows + [dict(r, state="new", region="new") for r in rows[:2]])


@pytest.mark.parametrize("arm", ARMS)
def test_changed_controls_or_mismatched_initial_loss(arm):
    rows = _rows()
    rows[0]["loss"][arm][-1 if arm in {"base", "normal", "frozen"} else 0] = 1
    with pytest.raises(ValueError):
        summarize(rows)
