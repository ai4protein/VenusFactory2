"""Scientist's proposal grammar, exploration policy and transfer model for climate tasks."""

from __future__ import annotations

import hashlib
from copy import deepcopy

import numpy as np

from .forecast import MAX_STEPS, OPS, Forecast

POOL = 12
PROBES = 6
LEARNERS = ("adaptive", "frozen", "success", "generator", "explorer", "judge")


def founder():
    # Ridge prior on calibration gain, distance, movement toward the long
    # mean and complexity. Before seeing any transfers, use calibration gain.
    return {
        "generator": {"credit": [0.0] * len(OPS), "productions": []},
        "explorer": {"radius": 0.25, "diversity": 0.5},
        "judge": {"gram": (np.eye(4) * 0.1).tolist(), "rhs": [0.1, 0.0, 0.0, 0.0]},
    }


def tape(state, task, episode):
    """Matched random numbers independent of arm and number of previous repairs."""
    key = f"climate-rq3-v1/{state}/{task}/{episode}"
    seed = int.from_bytes(hashlib.sha256(key.encode("ascii")).digest()[:16], "big")
    return np.random.Generator(np.random.PCG64(seed)).random((POOL, 12))


def _draw(weights, u):
    cumulative = np.cumsum(weights)
    return min(len(weights) - 1, int(np.searchsorted(cumulative, cumulative[-1] * u)))


def construct(generator, draws):
    """Instantiate a new program, optionally expanding a learned production.

    A production is an ordered prefix with a free window, followed by a
    residual correction and a fresh instruction. It cannot replay its source.
    """
    if draws.shape != (POOL, 12) or not np.isfinite(draws).all() or not ((draws >= 0) & (draws < 1)).all():
        raise ValueError("Invalid proposal tape")
    weights = np.exp(np.clip(generator["credit"], -3, 3))
    rules = generator["productions"]
    programs = []
    for r in draws:
        steps = []
        origin = None
        if rules and r[0] < 0.65:
            rule = rules[_draw([m["weight"] for m in rules], r[1])]
            origin = deepcopy(rule["source"])
            steps = deepcopy(rule["prefix"])
            # Perturb the free window away from its recorded value.
            old = steps[0][1]
            steps[0][1] = 3 + (old - 3 + 1 + int(27 * r[2])) % 28
            steps.append(["rescale", 10, rule["factor"]])
        count = 1 if steps else 1 + int(r[2] * 3)
        for j in range(count):
            a, b, c = r[3 + 3 * j : 6 + 3 * j]
            op = OPS[_draw(weights, a)]
            steps.append([op, 3 + int(28 * b), float(round(1.5 * c - 0.25, 8))])
        programs.append({"program": steps, "origin": origin})
    return programs


def _rms(vector):
    return float(np.sqrt(np.mean(vector**2)))


def explore(policy, window: Forecast, draws):
    """Allocate labels before the calibration decade is visible."""
    base = window.predict([])
    candidates = construct(policy["generator"], draws)
    changes = []
    for row in candidates:
        pred = window.predict(row["program"])
        change = window.correction(pred, base)
        row.update(forecast=pred, distance=_rms(change), status="unprobed")
        changes.append(change)
    params = policy["explorer"]
    selected = []
    for _ in range(PROBES):

        def priority(i):
            proximity = abs(candidates[i]["distance"] - params["radius"])
            novelty = min([candidates[i]["distance"]] + [_rms(changes[i] - changes[j]) for j in selected])
            return params["diversity"] * min(novelty, 1.0) - (1 - params["diversity"]) * proximity

        selected.append(max((i for i in range(POOL) if i not in selected), key=priority))
    return {"base": base, "candidates": candidates, "probes": selected}


def decide(policy, window, calibration, trial):
    """Return the selected executable program. Trial retains all rejected probes."""
    params = policy["judge"]
    coeff = np.linalg.solve(np.asarray(params["gram"]), np.asarray(params["rhs"]))
    baseline = trial["base"]
    initial = window.loss(baseline, calibration)
    long = window.correction(window.years.mean(axis=0).tolist(), baseline)
    best = 0.0
    chosen = None
    for idx in trial["probes"]:
        row = trial["candidates"][idx]
        pred = row["forecast"]
        loss = window.loss(pred, calibration)
        d = window.correction(pred, baseline)
        features = [initial - loss, row["distance"], _rms(long) - _rms(long - d), len(row["program"]) / MAX_STEPS]
        gain = float(coeff @ features)
        row.update(calibration_loss=loss, features=features, predicted_gain=gain, status="rejected")
        if gain > best and pred is not None and np.isfinite(calibration).all():
            chosen, best = idx, gain
    trial.update(chosen=chosen, base_loss=initial, coefficients=coeff.tolist())
    if chosen is None:
        return []
    row = trial["candidates"][chosen]
    row["status"] = "selected"
    return row["program"]


def _production(row, window, target, baseline, source):
    # Fit a *directional* repair against the historical residual. Failed
    # overshoots can create a useful contraction or reverse a trend.
    d = window.correction(row["transfer"], baseline)
    norm = float(d @ d)
    if norm < 1e-12 or len(row["program"]) > MAX_STEPS - 2:
        return None
    residual = window.correction(target.mean(axis=0).tolist(), baseline)
    factor = round(float(np.clip(d @ residual / norm, -1.5, 1.5)), 8)
    improvement = _rms(residual) - _rms(residual - factor * d)
    if improvement <= 1e-8:
        return None
    return {
        "prefix": deepcopy(row["program"]),
        "factor": factor,
        "source": source,
        "weight": float(improvement),
        "from_failure": row["failed"],
    }


def learn(arm, policy, trial, window, target, episode):
    """Update three distinct parts of a policy with held-forward historical errors.

    No state is mutated in place. A rejected proposal can supply information
    without becoming the solver. The frozen arm receives the same assessment.
    """
    if arm not in LEARNERS:
        raise ValueError("Unknown learning arm")
    child = deepcopy(policy)
    forecast = window.predict([])
    start = window.loss(forecast, target)
    trial.update(transfer_base=forecast, transfer_base_loss=start)
    eligible = []
    for idx in trial["probes"]:
        row = trial["candidates"][idx]
        pred = window.predict(row["program"])
        loss = window.loss(pred, target)
        gain = start - loss
        row.update(transfer=pred, transfer_loss=loss, failed=gain <= 0, realized_gain=gain)
        usable = pred is not None and row["forecast"] is not None and np.isfinite(target).all() and trial["valid"]
        row["learned_from"] = bool(usable and arm != "frozen" and (arm != "success" or gain > 0))
        if row["learned_from"]:
            eligible.append((idx, row))
    if not eligible:
        return child
    all_parts = arm in ("adaptive", "success")
    if all_parts or arm == "generator":
        gen = child["generator"]
        proposed = []
        for idx, row in eligible:
            credit = float(np.tanh(8 * row["realized_gain"]))
            op = row["program"][-1][0]
            gen["credit"][OPS.index(op)] += credit
            rule = _production(row, window, target, forecast, [episode, idx])
            if rule is not None:
                proposed.append(rule)
        new = sorted(proposed, key=lambda m: -m["weight"])[:2]
        gen["productions"] = (new + gen["productions"])[:8]
    if all_parts or arm == "explorer":
        explorer = child["explorer"]
        distances = np.array([r["distance"] for _, r in eligible])
        gains = np.array([r["realized_gain"] for _, r in eligible])
        weights = np.exp(np.clip(12 * gains, -6, 6))
        radius = float(np.clip(np.average(distances, weights=weights), 0.02, 1.0))
        explorer["radius"] = 0.5 * (explorer["radius"] + radius)
        # A high failure rate shifts the next round toward diverse corrections.
        explorer["diversity"] = 0.5 * (explorer["diversity"] + 0.1 + 0.8 * float(np.mean(gains <= 0)))
    if all_parts or arm == "judge":
        judge = child["judge"]
        x = np.array([r["features"] for _, r in eligible])
        y = np.array([r["realized_gain"] for _, r in eligible])
        judge["gram"] = (np.asarray(judge["gram"]) + x.T @ x).tolist()
        judge["rhs"] = (np.asarray(judge["rhs"]) + x.T @ y).tolist()
    return child


def adapt(policy, task, observations, draws):
    """Use one labelled adaptation decade. Return a portable program and its decision trail."""
    if observations.shape != (40, 12):
        raise ValueError("Expected thirty context years and ten calibration years")
    context = Forecast(task, observations[:30])
    trial = explore(policy, context, draws)
    trial["valid"] = bool(context.valid and np.isfinite(observations[30:]).all())
    program = decide(policy, context, observations[30:], trial)
    return program, trial


def advance(arm, policy, task, observations, draws, episode):
    """Evaluate a historical decision ten years forward before revising the policy."""
    if observations.shape != (50, 12):
        raise ValueError("Expected fifty annual rows for one historical round")
    _, trial = adapt(policy, task, observations[:40], draws)
    window = Forecast(task, observations[10:40])
    child = learn(arm, policy, trial, window, observations[40:], episode)
    trial["transfer_valid"] = bool(window.valid and np.isfinite(observations[40:]).all())
    return child, trial
