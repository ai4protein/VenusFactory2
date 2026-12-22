"""Paired resampling checks use only generated losses."""

import json
from copy import deepcopy

import numpy as np
import pytest

from agent.scientist.review_study.inference import ARMS, DOMAINS, summarize


def panel():
    rows = []
    for d, domain in enumerate(DOMAINS):
        for seed in range(24):
            # Unequal strata, different group counts and a seed by group interaction.
            for j in range(3 + d):
                delta = 0.02 * (1 + d) + 0.0006 * (j + 1) * (seed + 1)
                loss = {a: [0.8] * 5 for a in ARMS}
                loss["base"] = [0.125 + delta] * 5
                loss["adaptive"] = [0.8 - g * delta for g in range(5)]
                for arm, offset in (("always", -0.3), ("veto", 0.2), ("static", 0.1)):
                    loss[arm][4] += offset
                rows.append(
                    {
                        "domain": domain,
                        "group": f"g{j}",
                        "seed": seed,
                        "shift": "seen" if j < 2 else "unseen",
                        "loss": loss,
                    }
                )
    return rows


def test_weights_pairing_and_decisions():
    assert DOMAINS == ("protein", "imaging", "rehab")
    rows = panel()
    s = summarize(rows)
    assert summarize(rows[::-1]) == s
    assert json.loads(json.dumps(s, allow_nan=False)) == s
    assert s["sustained_supported"] is True
    assert s["contrasts"]["base_minus_adaptive"]["upper"] < 0.0
    for d in DOMAINS:
        block = [row["loss"]["adaptive"] for row in rows if row["domain"] == d]
        assert s["by_domain"][d]["adaptive"] == pytest.approx(np.mean(block, axis=0))
    means = np.mean([s["by_domain"][d]["adaptive"] for d in DOMAINS], axis=0)
    assert s["means"]["adaptive"] == pytest.approx(means)
    assert means[4] != pytest.approx(np.mean([row["loss"]["adaptive"][4] for row in rows]))
    contrasts = s["contrasts"]
    assert len(contrasts) == 10
    for i in range(4):
        assert contrasts[f"g{i + 1}_minus_g{i}"]["estimate"] == pytest.approx(means[i] - means[i + 1])
    for arm in ("always", "veto", "static", "base"):
        assert contrasts[f"{arm}_minus_adaptive"]["estimate"] == pytest.approx(s["means"][arm][-1] - means[-1])
    assert contrasts["g4_minus_g0"]["estimate"] == pytest.approx(0.8 - means[-1])
    expected = s["by_shift"]["seen"]["adaptive"][4] - s["by_shift"]["unseen"]["adaptive"][4]
    assert contrasts["unseen_minus_seen"]["estimate"] == pytest.approx(expected)


def test_direct_cross_product_quantiles():
    rows = panel()
    s = summarize(rows)
    rng = np.random.Generator(np.random.PCG64(20261222))
    total = np.zeros(50_000)
    difference = np.zeros(50_000)
    for domain in DOMAINS:
        lookup = {(r["seed"], r["group"]): 0.8 - r["loss"]["adaptive"][4] for r in rows if r["domain"] == domain}
        cells = []
        for shift in ("seen", "unseen"):
            ids = sorted({r["group"] for r in rows if r["domain"] == domain and r["shift"] == shift})
            cells.append(np.array([[lookup[i, g] for g in ids] for i in range(24)]))
        for start in range(0, 50_000, 500):
            seeds = rng.integers(0, 24, size=(500, 24))
            gains = []
            for scores in cells:
                groups = rng.integers(0, scores.shape[1], size=(500, scores.shape[1]))
                gains.append(scores[seeds[:, :, None], groups[:, None, :]].mean(axis=1))
            total[start : start + 500] += np.column_stack(gains).mean(axis=1) / 3
            difference[start : start + 500] += (gains[1].mean(axis=1) - gains[0].mean(axis=1)) / 3
    # Per cell the strong baseline scores 0.125 + delta, while G4 gain is 4 * delta.
    baseline = 0.125 - 0.8 + 1.25 * total
    for name, sample in (
        ("g4_minus_g0", total),
        ("base_minus_adaptive", baseline),
        ("unseen_minus_seen", difference),
    ):
        c = s["contrasts"][name]
        assert [c["lower"], c["upper"]] == pytest.approx(
            np.quantile(sample, [0.05 / 20, 1 - 0.05 / 20], method="linear"), rel=0, abs=1e-12
        )


def test_unseen_contrast_compares_gains_under_different_starting_losses():
    rows = panel()
    for row in rows:
        if row["shift"] == "unseen":
            for arm in ARMS:
                # Change the starting difficulty while preserving all paired gains.
                row["loss"][arm] = [value - 0.1 for value in row["loss"][arm]]
    s = summarize(rows)
    gains = {label: scores["frozen"][4] - scores["adaptive"][4] for label, scores in s["by_shift"].items()}
    assert s["contrasts"]["unseen_minus_seen"]["estimate"] == pytest.approx(gains["unseen"] - gains["seen"])


def test_endpoint_gain_cannot_mask_a_reversal():
    rows = panel()
    for row in rows:
        row["loss"]["adaptive"][2] = 0.8
    s = summarize(rows)
    assert s["contrasts"]["g4_minus_g0"]["positive"]
    assert s["contrasts"]["g2_minus_g1"]["upper"] < 0.0
    assert not s["sustained_supported"]


def test_degenerate_increments_do_not_pass():
    rows = panel()
    for row in rows:
        row["loss"]["adaptive"] = [0.8, 0.6, 0.4, 0.2, 0.0]
    s = summarize(rows)
    assert s["contrasts"]["g4_minus_g0"]["lower"] == pytest.approx(0.8)
    assert not s["contrasts"]["g4_minus_g0"]["positive"]
    assert not s["sustained_supported"]


@pytest.mark.parametrize(
    "field,value",
    [
        ("domain", "unknown"),
        ("group", ""),
        ("group", " g"),
        ("group", None),
        ("seed", 24),
        ("seed", -1),
        ("seed", 0.0),
        ("seed", False),
        ("shift", "outer"),
        ("shift", "unseen"),
        ("loss", {}),
        ("unexpected", 1),
    ],
)
def test_reject_invalid_labels_or_fields(field, value):
    rows = panel()
    rows[0][field] = value
    with pytest.raises(ValueError):
        summarize(rows)


@pytest.mark.parametrize("value", [False, 1, 1.00001, -1e-9, "0", None, float("nan"), float("inf")])
def test_reject_invalid_losses(value):
    rows = panel()
    rows[0]["loss"]["veto"][2] = value
    with pytest.raises(ValueError):
        summarize(rows)


@pytest.mark.parametrize("arm", ARMS)
def test_reject_broken_pairing(arm):
    rows = panel()
    rows[10]["loss"][arm][1 if arm in ("base", "frozen") else 0] = 0.5
    with pytest.raises(ValueError):
        summarize(rows)


def test_require_complete_grid_and_controls():
    rows = panel()
    for incomplete in (
        [],
        rows[1:],
        rows + [deepcopy(rows[-1])],
        [row for row in rows if row["domain"] != "rehab"],
        [row for row in rows if not (row["domain"] == "rehab" and row["shift"] == "seen")],
        [row for row in rows if row["seed"] != 0],
    ):
        with pytest.raises(ValueError):
            summarize(incomplete)
    rows[0]["loss"]["adaptive"].pop()
    with pytest.raises(ValueError):
        summarize(rows)
