"""Synthetic proportions only. No catalogue access or astronomical runs."""

import json

import numpy as np
import pytest
from scripts.rsi.linear.inference import summarize


def _rows(steps=(0, 1, 3, 6)):
    rows = []
    for i in range(40):
        x = (4 + i % 5) / 64
        rows.append(
            {
                "updated": [1 / 8 + x * k for k in steps],
                "frozen": [1 / 8] * 4,
                "permuted": [1 / 4 + x * k / 2 for k in steps],
                "uniform": [1 / 16 + x * k / 4 for k in steps],
                "parent": [0, 1, 0, 1],
                "fixed_parent": [1, 0, 1, 0],
                "base": [0] * 4,
            }
        )
    return rows


def test_paired_lineage_intervals_and_all_fifteen_estimands():
    result = summarize(_rows())
    json.dumps(result, allow_nan=False)
    assert result["sustained_supported"] is True
    assert result["lineages"] == 40
    assert result["generations"] == [0, 1, 2, 3]
    assert result["raw_means"]["parent"] == [0, 1, 0, 1]
    assert result["raw_means"]["fixed_parent"] == [1, 0, 1, 0]
    assert result["raw_means"]["base"] == [0] * 4
    settings = result["bootstrap"]
    assert settings["paired"] and settings["replacement"]
    assert settings["unit"] == "lineage"
    assert settings["lineages_per_draw"] == 40
    assert settings["family_size"] == 15
    assert settings["resamples"] == 50_000
    assert settings["seed"] == 20261213
    assert settings["family_confidence"] == 0.95
    # Independent scalar reference for one paired replacement sample per draw.
    x = (4 + np.arange(40) % 5) / 64
    rng = np.random.default_rng(20261213)
    draws = rng.choice(x, size=(50_000, 40), replace=True).mean(axis=1)
    tails = [0.05 / 30, 1 - 0.05 / 30]
    assert settings["quantiles"] == pytest.approx(tails)
    bounds = np.quantile(draws, tails, method="linear")
    for label, factor, offset in (("A", 1, 0), ("C", 0.5, -1 / 8), ("D", 0.75, 1 / 16)):
        contrast = result["contrasts"][label]
        expected = offset + factor * x.mean() * np.array([0, 1, 3, 6])
        assert contrast["means"] == pytest.approx(expected)
        estimates = [*contrast["adjacent"], contrast["g3_minus_g0"], contrast["slope"]]
        for observed, scale in zip(estimates, (1, 2, 3, 6, 2), strict=True):
            assert observed["estimate"] == pytest.approx(factor * scale * x.mean())
            assert observed["sd"] == pytest.approx(factor * scale * x.std(ddof=1))
            assert [observed["lower"], observed["upper"]] == pytest.approx(factor * scale * bounds)
            assert observed["positive"] and not observed["degenerate"]


def test_no_change_is_not_support():
    result = summarize(_rows((0, 0, 0, 0)))
    assert result["sustained_supported"] is False
    for contrast in result["contrasts"].values():
        assert contrast["slope"]["estimate"] == 0
        assert all(step["degenerate"] and not step["positive"] for step in contrast["adjacent"])


def test_identical_positive_effects_cannot_pass():
    rows = _rows()
    rows = [dict(rows[0]) for _ in range(40)]
    result = summarize(rows)
    assert result["sustained_supported"] is False
    assert all(step["lower"] > 0 and step["degenerate"] for step in result["contrasts"]["A"]["adjacent"])


@pytest.mark.parametrize("steps", [(0, 0, 0, 6), (0, 2, 1, 6)])
def test_endpoint_and_positive_slope_do_not_override_plateau_or_reversal(steps):
    result = summarize(_rows(steps))
    assert result["sustained_supported"] is False
    a = result["contrasts"]["A"]
    assert a["g3_minus_g0"]["positive"] and a["slope"]["positive"]
    assert not a["adjacent"][1]["positive"]
    if steps[2] < steps[1]:
        assert a["adjacent"][1]["upper"] < 0


@pytest.mark.parametrize(("control", "label"), [("permuted", "C"), ("uniform", "D")])
def test_each_feedback_control_can_veto(control, label):
    rows = _rows()
    for row in rows:
        row[control] = row["updated"].copy()
    result = summarize(rows)
    assert result["sustained_supported"] is False
    assert all(step["positive"] for step in result["contrasts"]["A"]["adjacent"])
    assert not result["contrasts"][label]["adjacent"][2]["positive"]


def test_non_degenerate_zero_lower_bound_is_not_positive():
    rows = _rows()
    for row in rows[1:]:
        row["updated"][1] = row["updated"][0]
    first = summarize(rows)["contrasts"]["A"]["adjacent"][0]
    assert first["estimate"] > 0 and first["lower"] == 0 and first["sd"] > 0
    assert not first["positive"]


@pytest.mark.parametrize("n", [0, 1, 39, 41])
def test_strict_denominator(n):
    with pytest.raises(ValueError):
        summarize((_rows() * 2)[:n])


@pytest.mark.parametrize("value", [np.nan, np.inf, -np.inf, -0.001, 1.001, True, np.bool_(True), None, "0.4", [0]])
def test_invalid_proportion(value):
    rows = _rows()
    rows[-1]["fixed_parent"][-1] = value
    with pytest.raises(ValueError):
        summarize(rows)


def test_rows_and_vectors_require_the_frozen_schema():
    rows = _rows()
    for bad in (None, tuple(rows), np.zeros((40, 7, 4))):
        with pytest.raises(ValueError):
            summarize(bad)
    row = rows[0]
    for bad in (
        None,
        dict(row, extra=[1] * 4),
        {key: row[key] for key in row if key != "uniform"},
        dict(row, updated=[0.125] * 3),
        dict(row, base=[0] * 5),
        dict(row, parent=tuple(row["parent"])),
        dict(row, fixed_parent=np.ones(4)),
        dict(row, frozen=[0.125, 0.125, 0.25, 0.125]),
        dict(row, base=[0, 0, 0, 1]),
        dict(row, updated=[0, 0.125, 0.25, 0.25]),
    ):
        with pytest.raises(ValueError):
            summarize([*rows[1:], bad])
