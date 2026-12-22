"""Synthetic regression and decision checks for the bibliographic screening controller."""

import json
from copy import deepcopy

import numpy as np
import pytest

from agent.scientist.protein_literature.controller import decide, fit, predict, resolve


def samples():
    # Repeated observations per seed, unequal counts and a constant predictor.
    return [
        {
            "seed": s,
            "gate": [s * 0.2, j * 10.0, 3.0],
            "audit": [s * 0.2, j * 10.0, 3.0, (s + j) ** 2 / 100.0],
            "gain": (s - 11) / 150.0 + j * 0.01 + (s + j) ** 2 / 10000.0,
        }
        for s in range(24)
        for j in range(1 + s % 3)
    ]


def reference(rows, stage, query):
    """Independent augmented least squares fit with an unpenalized intercept."""
    x = np.array([r[stage] for r in rows])
    y = np.array([r["gain"] for r in rows])
    mean, sd = x.mean(axis=0), x.std(axis=0)
    sd[sd == 0] = 1.0
    z = np.column_stack((np.ones(len(y)), (x - mean) / sd))
    penalty = np.sqrt(10) * np.eye(z.shape[1])[1:]
    beta = np.linalg.lstsq(np.vstack((z, penalty)), np.r_[y, np.zeros(len(penalty))], rcond=None)[0]
    return beta[0] + ((query - mean) / sd) @ beta[1:]


@pytest.mark.parametrize(("stage", "query"), [("gate", [2.7, 11.0, 3.0]), ("audit", [2.7, 11.0, 3.0, 1.2])])
def test_refits_each_standardized_ridge_after_deleting_a_whole_seed(stage, query):
    rows = samples()
    before = deepcopy(rows)
    models = json.loads(json.dumps(fit(rows), allow_nan=False))
    assert rows == before
    mean = reference(rows, stage, query)
    omitted = np.array([reference([r for r in rows if r["seed"] != s], stage, query) for s in range(24)])
    se = np.sqrt((23 / 24) * np.sum((omitted - omitted.mean()) ** 2))
    assert se > 0
    predictions = np.asarray(models[stage]) @ np.r_[1.0, query]
    np.testing.assert_allclose(predictions, np.r_[mean, omitted], atol=1e-12, rtol=1e-12)
    assert predict(models[stage], query) == pytest.approx({"mean": mean, "se": se}, abs=1e-12, rel=1e-12)


def test_audit_only_features_cannot_change_the_gate_fit():
    rows = samples()
    before = fit(rows)
    for row in rows:
        row["audit"][-1] = 0.0
    after = fit(rows)
    assert after["gate"] == before["gate"]
    assert after["audit"] != before["audit"]


@pytest.mark.parametrize("patch", [{"seed": 24}, {"gate": [float("nan"), 1.0, 3.0]}, {"gain": float("inf")}])
def test_invalid_training_panel_fails(patch):
    rows = samples()
    rows[-1].update(patch)
    with pytest.raises(ValueError):
        fit(rows)


def test_missing_seed_and_invalid_prediction_fail():
    rows = samples()
    with pytest.raises(ValueError):
        fit(rows[1:])
    model = fit(rows)["gate"]
    with pytest.raises(ValueError):
        predict(model, [1.0, float("nan"), 3.0])
    with pytest.raises(ValueError):
        predict(model[:-1], [1.0, 2.0, 3.0])


def forecast(mean, se=0.0):
    return {"mean": mean, "se": se}


@pytest.mark.parametrize("arm", ["transfer", "veto"])
@pytest.mark.parametrize(
    ("changed", "margin", "expected"),
    [(False, 0.3, False), (True, -0.1, False), (True, 0.0, False), (True, 1e-11, False), (True, 1e-9, True)],
)
def test_acceptance_requires_change_and_positive_rounded_margin(arm, changed, margin, expected):
    verdict = decide(arm, forecast(0.1 + margin, 0.1), changed)
    assert verdict["accept"] is expected
    assert resolve(arm, verdict, forecast(0.2))["action"] == ("accept" if expected else "reject")


@pytest.mark.parametrize(
    ("arm", "mean", "expected"),
    [
        ("transfer", -0.2, "rollback"),
        ("transfer", -1e-11, "accept"),
        ("transfer", 0.0, "accept"),
        ("transfer", 0.1, "accept"),
        ("veto", -0.2, "accept"),
    ],
)
def test_audit_uses_mean_only_and_never_promotes_rejections(arm, mean, expected):
    approved = decide(arm, forecast(0.1), True)
    snapshot = deepcopy(approved)
    assert resolve(arm, approved, forecast(mean, 0.4))["action"] == expected
    assert approved == snapshot
    rejected = decide(arm, forecast(-0.1), True)
    assert resolve(arm, rejected, forecast(mean))["action"] == "reject"


def test_other_arms_are_outside_the_transfer_controller():
    approved = decide("transfer", forecast(0.1), True)
    with pytest.raises(ValueError):
        decide("legacy", forecast(0.1), True)
    with pytest.raises(ValueError):
        resolve("legacy", approved, forecast(-0.2))


def test_gate_replay_and_invalid_estimates():
    approved = decide("transfer", forecast(0.1), True)
    with pytest.raises(ValueError):
        resolve("transfer", {**approved, "accept": False}, forecast(0.1))
    with pytest.raises(ValueError):
        decide("transfer", forecast(0.1), 1)
    for bad in (forecast(float("nan")), forecast(0.1, -0.1), forecast(0.1, float("inf"))):
        with pytest.raises(ValueError):
            decide("veto", bad, True)
        with pytest.raises(ValueError):
            resolve("transfer", approved, bad)
