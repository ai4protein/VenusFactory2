"""Paired regional comparisons of Scientist climate forecasting policies."""

import numpy as np

ARMS = ("adaptive", "frozen", "success", "generator", "explorer", "judge", "base", "normal")
_TASKS = ("temp", "rain")
_CONTROLS = ("success", "generator", "explorer", "judge")
_GENERATIONS = 5
_REGIONS = 9
_DRAWS = 50_000
_SEED = 20261214
_PRIMARY = ("g1_minus_g0", "g2_minus_g1", "g3_minus_g2", "g4_minus_g3", "g4_minus_g0")
_CONTRASTS = (*_PRIMARY, *(f"{name}_minus_adaptive" for name in _CONTROLS))
_TAIL = 0.05 / (2 * len(_CONTRASTS))
_EPS = 1e-12


def _loss_matrix(loss):
    if not isinstance(loss, dict) or loss.keys() != set(ARMS):
        raise ValueError("Expected every climate arm")
    for arm, series in loss.items():
        if not isinstance(series, list) or len(series) != _GENERATIONS:
            raise ValueError(f"Expected five losses for {arm}")
        for value in series:
            if (
                isinstance(value, bool | np.bool_)
                or not isinstance(value, int | float | np.integer | np.floating)
                or not 0 <= value <= 5
            ):
                raise ValueError(f"Invalid loss for {arm}")
    for arm in ("base", "normal", "frozen"):
        if any(x != loss[arm][0] for x in loss[arm]):
            raise ValueError(f"{arm} changed across generations")
    for arm in ("adaptive", *_CONTROLS):
        if loss[arm][0] != loss["frozen"][0]:
            raise ValueError(f"{arm} differs from the common initial policy")
    return np.asarray([loss[name] for name in ARMS], dtype=np.float64)


def _regional_scores(rows):
    if not isinstance(rows, list):
        raise ValueError("Expected climate score rows")
    groups = {}
    owners = {}
    for row in rows:
        if not isinstance(row, dict) or row.keys() != {"region", "state", "task", "loss"}:
            raise ValueError("Invalid climate score fields")
        region, state, task = row["region"], row["state"], row["task"]
        if any(not isinstance(s, str) or not s or s.strip() != s for s in (state, region)):
            raise ValueError("Missing or untrimmed state or region")
        if owners.setdefault(state, region) != region:
            raise ValueError("State assigned to multiple regions")
        scores = groups.setdefault(region, {}).setdefault(state, {})
        if not isinstance(task, str) or task not in _TASKS or task in scores:
            raise ValueError("Unknown or repeated state task")
        scores[task] = _loss_matrix(row["loss"])
    if len(groups) != _REGIONS:
        raise ValueError("Expected nine regions")
    # Canonical order also fixes which region each resampling index addresses.
    regional = []
    for region in sorted(groups):
        states = groups[region]
        if any(set(tasks) != set(_TASKS) for tasks in states.values()):
            raise ValueError("Missing paired state task")
        regional.append(np.mean([[states[s][t] for t in _TASKS] for s in sorted(states)], axis=0))
    return sorted(groups), len(owners), np.stack(regional)


def _intervals(regional):
    adaptive = regional["adaptive"]
    gain = regional["frozen"] - adaptive
    effects = np.column_stack(
        (np.diff(gain, axis=1), gain[:, -1] - gain[:, 0], *(regional[c][:, -1] - adaptive[:, -1] for c in _CONTROLS))
    )
    rng = np.random.Generator(np.random.PCG64(_SEED))
    indices = rng.integers(0, _REGIONS, size=(_DRAWS, _REGIONS), dtype=np.int64)
    # Use the same region draws for each comparison. Bound peak memory by batching.
    samples = np.empty((_DRAWS, len(_CONTRASTS)))
    for start in range(0, _DRAWS, 1000):
        batch = samples[start : start + 1000]
        batch[:] = effects[indices[start : start + len(batch)]].mean(axis=1)
    bounds = np.quantile(samples, [_TAIL, 1 - _TAIL], axis=0, method="linear")
    estimates = effects.mean(axis=0)
    deviations = (effects - effects[0]).std(axis=0, ddof=1)
    result = {}
    for i, name in enumerate(_CONTRASTS):
        lower, upper = bounds[:, i]
        degenerate = bool(deviations[i] <= _EPS or upper - lower <= _EPS)
        result[name] = {
            "estimate": float(estimates[i]),
            "sd": float(deviations[i]),
            "lower": float(lower),
            "upper": float(upper),
            "degenerate": degenerate,
            "positive": bool(not degenerate and lower > _EPS),
        }
    return result


def summarize(rows):
    """Average paired task losses within states, states within regions and regions equally.

    The caller verifies the roster against the locked split. Only complete paired
    rows are accepted. All units from a region travel together through resampling.
    The five primary gains determine sustained support. The other four contrasts
    measure G4 control loss minus adaptive loss and share the interval adjustment.
    """
    regions, count, scores = _regional_scores(rows)
    regional = dict(zip(ARMS, scores.mean(axis=1).transpose(1, 0, 2), strict=True))
    means = {arm: values.mean(axis=0).tolist() for arm, values in regional.items()}
    by_task = {
        task: dict(zip(ARMS, matrix.tolist(), strict=True))
        for task, matrix in zip(_TASKS, scores.mean(axis=0), strict=True)
    }
    contrasts = _intervals(regional)
    return {
        "regions": regions,
        "states": count,
        "generations": list(range(_GENERATIONS)),
        "means": means,
        "by_task": by_task,
        "contrasts": contrasts,
        "sustained_supported": all(contrasts[key]["positive"] for key in _PRIMARY),
        "bootstrap": {
            "unit": "region",
            "paired": True,
            "replacement": True,
            "regions_per_draw": _REGIONS,
            "resamples": _DRAWS,
            "generator": "PCG64",
            "seed": _SEED,
            "interval": "two-sided percentile",
            "quantile_method": "linear",
            "correction": "Bonferroni",
            "family_size": len(_CONTRASTS),
            "family_confidence": 0.95,
            "quantiles": [_TAIL, 1 - _TAIL],
            "tolerance": _EPS,
        },
    }
