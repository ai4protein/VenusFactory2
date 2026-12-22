"""Continuous, experience-driven search over title screening strategies."""

import hashlib

import numpy as np

from .govern import close, propose


def sigmoid(x):
    return 1 / (1 + np.exp(-np.clip(x, -36, 36)))


def _logits(x, y, penalty):
    # Fit only the leading labeled rows, predict all years in the same coordinates.
    design = np.column_stack((np.ones(len(x)), x))
    a = design[: len(y)]
    prior = np.diag([0.1] + [penalty] * x.shape[1])
    beta = np.zeros(design.shape[1])
    for _ in range(20):
        p = sigmoid(a @ beta)
        h = a.T @ ((p * (1 - p))[:, None] * a) + prior
        step = np.linalg.solve(h, a.T @ (y - p) - prior @ beta)
        beta += step / max(1.0, np.linalg.norm(step) / 2)
    return design @ beta


def basis(x, fit_y):
    fit = x[: len(fit_y)]
    x = np.clip((x - fit.mean(axis=0)) / np.maximum(fit.std(axis=0), 0.1), -6, 6)
    base = _logits(x, fit_y, 4)
    return np.column_stack(
        (
            base,
            np.ones(len(x)),
            base,
            _logits(x, fit_y, 64) - base,
            _logits(x[:, 9:], fit_y, 4) - base,
            _logits(x[:, :9], fit_y, 4) - base,
        )
    )


def founder():
    return {
        "center": [0.0] * 5,
        "scale": [0.45, 0.25, 0.55, 0.4, 0.2],
        "explore": 0.5,
        "gram": (4 * np.eye(3)).tolist(),
        "rhs": [4.0, 0.0, 0.0],
    }


def _tape(key):
    seed = int.from_bytes(hashlib.sha256(key.encode("ascii")).digest()[:16], "big")
    return np.random.Generator(np.random.PCG64(seed)).standard_normal((8, 5))


def _allocate(tape, explore):
    nearest = np.linalg.norm(tape, axis=1)
    novelty = nearest.copy()
    picked = []
    for _ in range(4):
        raw = explore * novelty - (1 - explore) * nearest if picked else -nearest
        idx = max((i for i in range(8) if i not in picked), key=lambda i: round(float(raw[i]), 10))
        picked.append(idx)
        novelty = np.minimum(novelty, np.linalg.norm(tape - tape[idx], axis=1))
    return picked


def probabilities(design, changes):
    return sigmoid(design[:, :1] + design[:, 1:] @ np.asarray(changes).T)


def losses(block, changes):
    design, y, cluster, counts = block
    cost = (probabilities(design, changes) - y[:, None]) ** 2
    return np.stack([np.bincount(cluster, weights=c) / counts for c in cost.T], axis=1)


def search(policy, calibration, key):
    tape = _tape(key)
    candidates = policy["center"] + tape * policy["scale"]
    ids = _allocate(tape, policy["explore"])
    trials = np.vstack([np.zeros(5), candidates[ids]])
    scored = losses(calibration, trials)
    diff = scored[:, :1] - scored[:, 1:]
    features = np.column_stack(
        (diff.mean(axis=0) * 100, diff.std(axis=0, ddof=1) * 10, np.linalg.norm(trials[1:], axis=1))
    )
    forecast = features @ np.linalg.solve(policy["gram"], policy["rhs"])
    ranking = [0.0, *(round(float(v), 10) for v in forecast)]
    choice = ranking.index(max(ranking))
    return {
        "key": key,
        "candidates": candidates.tolist(),
        "probes": ids,
        "trials": trials.tolist(),
        "calibration": scored.mean(axis=0).tolist(),
        "features": features.tolist(),
        "predicted_points": forecast.tolist(),
        "selected": choice,
        "program": trials[choice].tolist(),
    }


def learn(policy, sources, generation, prefix):
    history = {}
    features, programs, outcomes = [], [], []
    for name, data in sources.items():
        run = search(policy, data["calibration"], f"{prefix}/{name}/learn")
        loss = losses(data["rounds"][generation]["learn"], run["trials"]).mean(axis=0)
        gains = 100 * (loss[0] - loss[1:])
        history[name] = {**run, "learn_loss": loss.tolist(), "learn_points": gains.tolist()}
        features.extend(run["features"])
        programs.extend(run["trials"][1:])
        outcomes.extend(gains)
    x, y, p = np.asarray(features), np.asarray(outcomes), np.asarray(programs)
    # Include the unchanged programme in the reward distribution.
    weights = np.exp(np.clip(np.r_[0.0, y], -6, 6))
    weights /= weights.sum()
    support = np.vstack((np.zeros(5), p))
    mean = weights @ support
    spread = np.sqrt(weights @ ((support - mean) ** 2))
    failure = float(np.mean(np.round(y, 8) <= 0))
    initial = np.asarray(founder()["scale"])
    child = {
        "center": (0.4 * np.asarray(policy["center"]) + 0.6 * mean).tolist(),
        "scale": np.clip(0.6 * np.asarray(policy["scale"]) + 0.4 * spread, 0.25 * initial, 2 * initial).tolist(),
        "explore": 0.5 * policy["explore"] + 0.5 * (0.15 + 0.7 * failure),
        "gram": (policy["gram"] + x.T @ x).tolist(),
        "rhs": (policy["rhs"] + x.T @ y).tolist(),
    }
    return child, history


def compare(sources, generation, paired, phase):
    estimates = []
    variances = []
    details = {}
    for name, data in sources.items():
        programs = [run["program"] for run in paired[name]]
        group_loss = losses(data["rounds"][generation][phase], programs)
        diff = group_loss[:, 0] - group_loss[:, 1]
        estimates.append(diff.mean())
        variances.append(diff.var(ddof=1) / len(diff))
        details[name] = group_loss.tolist()
    return {"gain": float(np.mean(estimates)), "se": float(np.sqrt(sum(variances)) / len(sources))}, details


def train(arm, sources, key):
    """A rotation supplies two donors only. No recipient records enter learning."""
    states, history, memory = [founder()], [], []
    for i in range(4):
        parent = states[-1]
        prefix = f"{key}/{i + 1}"
        child, observations = learn(parent, sources, i, prefix)
        paired = {
            name: [search(s, data["calibration"], f"{prefix}/{name}/verify") for s in (parent, child)]
            for name, data in sources.items()
        }
        gate, gate_losses = compare(sources, i, paired, "gate")
        provisional = propose(arm, memory, gate)
        audit, audit_losses = compare(sources, i, paired, "audit")
        final, memory = close(arm, memory, gate, provisional, audit)
        states.append(child if final["action"] == "accept" else parent)
        history.append(
            {
                "generation": i + 1,
                "parent": parent,
                "child": child,
                "deployed": states[-1],
                "learn": observations,
                "paired": paired,
                "gate": gate_losses,
                "provisional": provisional,
                "audit": audit_losses,
                "final": final,
            }
        )
    return states, history
