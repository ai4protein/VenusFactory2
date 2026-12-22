"""Synthetic journal scores for the paired literature screening analysis."""

import json
from copy import deepcopy

import numpy as np
import pytest

from agent.scientist.protein_literature.inference import ARMS, DOMAINS, summarize

_CONTROLS = ("legacy", "always", "static", "veto")


def panel():
    rows = []
    for d, domain in enumerate(DOMAINS):
        for seed in range(24, 48):
            for j in range(3 + d):
                # A seed by journal interaction makes the crossed resampling observable.
                delta = 0.02 + 0.0005 * (j + 1) * (seed - 23)
                start = 0.6 + 0.01 * j
                loss = {arm: [start] * 5 for arm in ARMS}
                loss["base"] = [0.0 if j == 0 else 1.0] * 5
                rate = (1.0, 0.5, -0.9)[d]
                loss["transfer"] = [start - (g + g * g * 0.01) * delta * rate for g in range(5)]
                for i, arm in enumerate(_CONTROLS):
                    loss[arm][4] -= (0.5 + i) * delta
                rows.append({"domain": domain, "group": f"j{10 - j}", "seed": seed, "loss": loss})
    return rows


def test_domain_results_and_decisions():
    assert DOMAINS == ("engineering", "folding", "structure")
    assert ARMS == ("transfer", "legacy", "always", "frozen", "static", "veto", "base")
    rows = panel()
    result = summarize(rows)
    assert summarize(rows[::-1]) == result
    assert json.loads(json.dumps(result, allow_nan=False)) == result
    assert result.keys() == {"by_domain", "contrasts", "sustained_supported", "governance_supported"}
    assert result["sustained_supported"] is True
    assert result["governance_supported"] is True
    assert result["contrasts"]["folding_g4"]["lower"] > 0.0
    assert result["contrasts"]["structure_g4"]["upper"] < 0.0
    for domain in DOMAINS:
        for arm in ARMS:
            scores = [r["loss"][arm] for r in rows if r["domain"] == domain]
            assert result["by_domain"][domain][arm] == pytest.approx(np.mean(scores, axis=0))


def test_all_intervals_against_direct_cross_product():
    rows = panel()
    contrasts = summarize(rows)["contrasts"]
    assert len(contrasts) == 11
    rng = np.random.Generator(np.random.PCG64(20261223))
    for domain in DOMAINS:
        lookup = {(r["seed"], r["group"]): r["loss"] for r in rows if r["domain"] == domain}
        ids = sorted({group for _, group in lookup})
        effects = {}
        for key, loss in lookup.items():
            transfer = loss["transfer"]
            if domain == "engineering":
                row = {f"g{i + 1}_minus_g{i}": transfer[i] - transfer[i + 1] for i in range(4)}
                row["g4_minus_g0"] = transfer[0] - transfer[4]
                row.update({f"{arm}_minus_transfer": loss[arm][4] - transfer[4] for arm in _CONTROLS})
            else:
                row = {f"{domain}_g4": loss["frozen"][4] - transfer[4]}
            effects[key] = row
        names = list(effects[24, ids[0]])
        cells = np.array([[[effects[s, j][name] for name in names] for j in ids] for s in range(24, 48)])
        draws = np.empty((50_000, len(names)))
        for start in range(0, 50_000, 500):
            seeds = rng.integers(0, 24, size=(500, 24))
            journals = rng.integers(0, len(ids), size=(500, len(ids)))
            draws[start : start + 500] = cells[seeds[:, :, None], journals[:, None, :]].mean(axis=(1, 2))
        for i, name in enumerate(names):
            effect = contrasts[name]
            assert effect["estimate"] == pytest.approx(cells[:, :, i].mean())
            bounds = np.quantile(draws[:, i], [0.05 / 22, 1 - 0.05 / 22], method="linear")
            assert [effect["lower"], effect["upper"]] == pytest.approx(bounds, rel=0, abs=1e-12)


def test_reversal_with_positive_endpoint():
    rows = panel()
    for row in rows:
        row["loss"]["transfer"][2] = row["loss"]["frozen"][0]
    result = summarize(rows)
    assert result["contrasts"]["g4_minus_g0"]["positive"]
    assert result["contrasts"]["g2_minus_g1"]["upper"] < 0.0
    assert not result["sustained_supported"]
    assert result["governance_supported"]


@pytest.mark.parametrize("arm", _CONTROLS)
def test_each_control_can_block_governance(arm):
    rows = panel()
    for row in rows:
        row["loss"][arm][4] = row["loss"]["transfer"][4] - 0.05
    result = summarize(rows)
    assert result["contrasts"][f"{arm}_minus_transfer"]["upper"] < 0.0
    assert not result["governance_supported"]
    assert result["sustained_supported"]


def test_degenerate_positive_gain_does_not_pass():
    rows = panel()
    for row in rows:
        loss = row["loss"]
        loss["transfer"] = [loss["frozen"][0] - g * 0.1 for g in range(5)]
    result = summarize(rows)
    assert result["contrasts"]["g4_minus_g0"]["lower"] == pytest.approx(0.4)
    assert not result["contrasts"]["g4_minus_g0"]["positive"]
    assert not result["sustained_supported"]


@pytest.mark.parametrize(
    "field,value",
    [
        ("domain", "unknown"),
        ("group", ""),
        ("group", " j"),
        ("group", None),
        ("seed", 23),
        ("seed", 48),
        ("seed", 24.0),
        ("seed", False),
        ("loss", {}),
        ("unexpected", 1),
    ],
)
def test_reject_invalid_rows(field, value):
    rows = panel()
    rows[0][field] = value
    with pytest.raises(ValueError):
        summarize(rows)


@pytest.mark.parametrize("value", [True, 1, 1.001, -1e-9, "0", None, float("nan"), float("inf")])
def test_reject_invalid_losses(value):
    rows = panel()
    rows[-1]["loss"]["transfer"][1] = value
    with pytest.raises(ValueError):
        summarize(rows)


@pytest.mark.parametrize("arm", ARMS)
def test_reject_broken_pairing(arm):
    rows = panel()
    rows[0]["loss"][arm][1 if arm in ("base", "frozen") else 0] = 0.5
    with pytest.raises(ValueError):
        summarize(rows)


def test_require_complete_grid_and_series():
    rows = panel()
    for incomplete in (
        [],
        rows[1:],
        rows + [deepcopy(rows[-1])],
        [row for row in rows if row["domain"] != "structure"],
        [row for row in rows if row["seed"] != 24],
    ):
        with pytest.raises(ValueError):
            summarize(incomplete)
    rows[0]["loss"]["transfer"].pop()
    with pytest.raises(ValueError):
        summarize(rows)
