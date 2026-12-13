"""Locked, paired lineage-level inference for LINEAR period recovery."""

import numpy as np

_LINEAGES = 40
_GENERATIONS = 4
_DRAWS = 50_000
_SEED = 20261213
_COMPARATORS = {"A": "frozen", "C": "permuted", "D": "uniform"}
_FIELDS = ("updated", "frozen", "permuted", "uniform", "parent", "fixed_parent", "base")
_FAMILY_SIZE = 15
_TAIL = 0.05 / (2 * _FAMILY_SIZE)


def _validated(scores):
    """Require every assigned lineage, including those with failed recoveries."""
    if not isinstance(scores, list) or len(scores) != _LINEAGES:
        raise ValueError("Expected exactly 40 ordered LINEAR lineages")
    for index, row in enumerate(scores):
        if not isinstance(row, dict) or row.keys() != set(_FIELDS):
            raise ValueError(f"Invalid score fields at lineage {index}")
        for name, series in row.items():
            if not isinstance(series, list) or len(series) != _GENERATIONS:
                raise ValueError(f"Expected four generations for {name} at lineage {index}")
            for value in series:
                if (
                    isinstance(value, (bool, np.bool_))
                    or not isinstance(value, (int, float, np.integer, np.floating))
                    or not 0 <= value <= 1
                ):
                    raise ValueError(f"Invalid recovery proportion for {name} at lineage {index}")
        for name in ("base", "frozen"):
            if any(v != row[name][0] for v in row[name][1:]):
                raise ValueError(f"{name} varies across generations at lineage {index}")
        if row["updated"][0] != row["frozen"][0]:
            raise ValueError(f"Initial updater differs from frozen updater at lineage {index}")
    return {k: np.asarray([row[k] for row in scores], dtype=np.float64) for k in _FIELDS}


def _simultaneous_intervals(effects):
    """Resample whole rows with the same index matrix for all fifteen estimates."""
    rng = np.random.Generator(np.random.PCG64(_SEED))
    draws = np.empty((_DRAWS, _FAMILY_SIZE))
    for start in range(0, _DRAWS, 1000):
        batch = draws[start : start + 1000]
        indices = rng.integers(0, _LINEAGES, size=(len(batch), _LINEAGES), dtype=np.int64)
        batch[:] = effects[indices].mean(axis=1)
    bounds = np.quantile(draws, [_TAIL, 1 - _TAIL], axis=0, method="linear")
    estimates = effects.mean(axis=0)
    # Center at an observation first so identical non-binary floats have exactly zero SD.
    sds = (effects - effects[0]).std(axis=0, ddof=1)
    intervals = []
    for i in range(_FAMILY_SIZE):
        # True nonzero steps in this design are far above double-precision noise.
        degenerate = bool(sds[i] < 1e-12)
        lower, upper = bounds[:, i]
        lower = 0.0 if abs(lower) < 1e-12 else lower
        upper = 0.0 if abs(upper) < 1e-12 else upper
        intervals.append(
            {
                "estimate": float(estimates[i]),
                "lower": float(lower),
                "upper": float(upper),
                "sd": float(sds[i]),
                "degenerate": degenerate,
                "positive": bool(not degenerate and lower > 0),
            }
        )
    return intervals


def summarize(scores):
    """Return the preregistered LINEAR RQ3 contrasts, in absolute proportions.

    Each of 40 independent lineages supplies seven paired four-generation series.
    The same physical objects may be scored across arms within one lineage.
    Repeated generations, support-label rotations and individual objects never
    become additional bootstrap units. The caller must establish disjoint lineages.

    A, C and D compare one genuine-feedback update from the common solver with
    the original updater, rotated feedback and uniform solver choice, respectively.
    Sustained support requires all nine adjacent simultaneous lower bounds to
    exceed zero, with nonzero lineage variation. Slopes and endpoints belong to
    the interval family but cannot compensate for a failed adjacent comparison.
    """
    raw = _validated(scores)
    contrasts = {}
    blocks = []
    for label, control in _COMPARATORS.items():
        delta = raw["updated"] - raw[control]
        adjacent = np.diff(delta, axis=1)
        endpoint = delta[:, 3] - delta[:, 0]
        # OLS with an intercept on 0, 1, 2, 3 has weights (-3, -1, 1, 3) / 10.
        slope = (3 * endpoint + (delta[:, 2] - delta[:, 1])) / 10
        blocks.append(np.column_stack((adjacent, endpoint, slope)))
        contrasts[label] = {"definition": f"updated - {control}", "means": delta.mean(axis=0).tolist()}

    intervals = _simultaneous_intervals(np.column_stack(blocks))
    for index, result in enumerate(contrasts.values()):
        start = index * 5
        result["adjacent"] = intervals[start : start + 3]
        result["g3_minus_g0"] = intervals[start + 3]
        result["slope"] = intervals[start + 4]

    return {
        "lineages": len(scores),
        "generations": list(range(_GENERATIONS)),
        "raw_means": {name: values.mean(axis=0).tolist() for name, values in raw.items()},
        "bootstrap": {
            "unit": "lineage",
            "paired": True,
            "replacement": True,
            "lineages_per_draw": _LINEAGES,
            "resamples": _DRAWS,
            "generator": "PCG64",
            "seed": _SEED,
            "interval": "two-sided percentile",
            "quantile_method": "linear",
            "correction": "Bonferroni",
            "family_size": _FAMILY_SIZE,
            "family_confidence": 0.95,
            "quantiles": [_TAIL, 1 - _TAIL],
        },
        "contrasts": contrasts,
        "sustained_supported": all(item["positive"] for c in contrasts.values() for item in c["adjacent"]),
    }
