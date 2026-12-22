"""Predict the consequences of changing a bibliographic screening policy."""

import math

import numpy as np

from ..review_study.govern import propose


def _regression(x, y):
    center = x.mean(axis=0)
    scale = x.std(axis=0)
    scale[scale < 1e-10] = 1
    z = (x - center) / scale
    beta = np.linalg.solve(z.T @ z + 10 * np.eye(z.shape[1]), z.T @ (y - y.mean())) / scale
    return [float(y.mean() - center @ beta), *beta.tolist()]


def fit(samples):
    """Unpenalized intercept, standardized predictors, ridge penalty 10.

    Refit standardization and the regression jointly in each seed deletion.
    The spread measures sensitivity to historical search seeds only.
    """
    if any(type(r["seed"]) is not int for r in samples):
        raise ValueError("Expected integer seed IDs")
    ids = np.array([r["seed"] for r in samples])
    if set(ids) != set(range(24)):
        raise ValueError("Expected active observations for each historical seed")
    y = np.asarray([r["gain"] for r in samples], dtype=float)
    models = {}
    for stage in ("gate", "audit"):
        x = np.asarray([r[stage] for r in samples], dtype=float)
        if x.ndim != 2 or x.shape[1] == 0 or y.ndim != 1 or not (np.isfinite(x).all() and np.isfinite(y).all()):
            raise ValueError("Invalid training values")
        models[stage] = [_regression(x, y)] + [_regression(x[ids != k], y[ids != k]) for k in range(24)]
    return models


def predict(model, x):
    values = np.asarray(model) @ np.asarray([1.0, *x])
    if values.shape != (25,) or not np.isfinite(values).all():
        raise ValueError("Invalid forecast")
    return {"mean": float(values[0]), "se": float(math.sqrt(23) * np.std(values[1:]))}


def _check(arm, forecast):
    if (
        arm not in ("transfer", "veto")
        or not all(math.isfinite(forecast[k]) for k in ("mean", "se"))
        or forecast["se"] < 0
    ):
        raise ValueError("Unknown arm or invalid estimate")


def decide(arm, forecast, changed):
    _check(arm, forecast)
    if type(changed) is not bool:
        raise ValueError("An explicit program comparison is required")
    ok = round(forecast["mean"] - forecast["se"], 10) > 0
    return {
        "accept": changed and ok,
        "changed": changed,
        "forecast": forecast.copy(),
        "reason": "unchanged" if not changed else ("positive_margin" if ok else "insufficient_margin"),
    }


def resolve(arm, preliminary, revision):
    _check(arm, revision)
    if type(preliminary["accept"]) is not bool or preliminary != decide(
        arm, preliminary["forecast"], preliminary["changed"]
    ):
        raise ValueError("Gate verdict mismatch")
    action = "reject"
    if preliminary["accept"]:
        action = "rollback" if arm == "transfer" and round(revision["mean"], 10) < 0 else "accept"
    return {"gate_accept": preliminary["accept"], "action": action, "revision": revision.copy()}


def features(protein, previous, candidate, memory, gate, audit=None):
    """All current application features come from the old calibration period."""
    signal = propose("adaptive", memory, gate)
    delta = np.subtract(candidate["program"], previous["program"])

    def measures(run):
        s = run["selected"]
        return run["features"][s - 1] if s else [0.0] * 3

    changes = [*delta.tolist(), *np.subtract(measures(candidate), measures(previous)).tolist()]
    x = [
        *changes,
        float(protein),
        *(v * float(protein) for v in changes),
        gate["gain"],
        gate["se"],
        signal["forecast"],
        signal["uncertainty"],
    ]
    if audit is not None:
        x.extend((audit["gain"], audit["se"]))
    return x


def examples(record, gains):
    """Collapse matching comparisons across arms within a seed and round.

    Keep the ledger for every attempt. Unchanged applications have known zero
    incremental utility and are handled by the deterministic no-change rule.
    """
    d, s = record["domain"], record["seed"]
    seen = set()
    for arm, steps in record["arms"].items():
        memory = []
        runs = record["application"][arm]
        previous = runs[0]
        for i, (step, candidate) in enumerate(zip(steps, runs[1:], strict=True), 1):
            f = step["final"]
            gate = {"gain": f["gate_gain"], "se": f["gate_se"]}
            audit = {"gain": f["audit_gain"], "se": f["audit_se"]}
            args = (d == "protein", previous, candidate, memory, gate)
            fields = features(*args, audit)
            signature = (i, tuple(fields))
            if previous["program"] != candidate["program"] and signature not in seen:
                seen.add(signature)
                yield {
                    "domain": d,
                    "seed": s,
                    "arm": arm,
                    "generation": i,
                    "gate": features(*args),
                    "audit": fields,
                    "gain": gains[(d, s, arm, i)],
                }
            if f["action"] == "accept":
                previous = candidate
            memory.append({"gate": gate, "audit": audit})
