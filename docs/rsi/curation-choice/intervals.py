"""Paired percentile intervals conditional on three fixed writer lineages."""
from math import fsum, isfinite
from random import Random


_SEEDS = {"act": 615901, "ias": 615902}


def _validate(task, series):
    if type(task) is not str or task not in _SEEDS:
        raise ValueError("Unknown task")
    if type(series) is not dict or not series:
        raise ValueError("Expected a nonempty comparison table")
    n = None
    for name, groups in series.items():
        if type(name) is not str or not name.strip():
            raise ValueError("Expected a comparison name")
        if type(groups) is not list or len(groups) < 2:
            raise ValueError("At least two groups are required")
        if n is None:
            n = len(groups)
        if len(groups) != n:
            raise ValueError("All comparisons must share the same groups")
        for group in groups:
            if (type(group) is not list or len(group) != 3
                    or any(type(x) is not float or not isfinite(x) for x in group)):
                raise ValueError("Expected three finite floating-point gains per group")
    return n


def _estimate(groups, indices):
    n = len(groups)
    means = [fsum(group)/3 for group in groups]
    writers = [round(fsum(column)/n, 9) for column in zip(*groups, strict=True)]
    # Re-sum the remaining groups to avoid cancellation from subtracting one
    # large group from a rounded total.
    drop = [fsum(means[:i] + means[i+1:])/(n-1) for i in range(n)]
    get = means.__getitem__
    draws = sorted(fsum(map(get, sample))/n for sample in indices)
    return dict(gain=round(fsum(means)/n, 9),
                interval=[round(draws[i], 9) for i in (500, 19499)],
                writers=writers, drop=[round(min(drop), 9), round(max(drop), 9)])


def contrasts(task: str, series: dict[str, list[list[float]]]) -> dict:
    """Average already scaled gains, resampling intact groups across comparisons.

    The caller supplies the same ordered groups and writers in every comparison.
    No writer or within-group observation is resampled separately.
    """
    n = _validate(task, series)
    rng = Random(_SEEDS[task])
    indices = [tuple(rng.randrange(n) for _ in range(n)) for _ in range(20000)]
    try:
        return {name: _estimate(groups, indices) for name, groups in series.items()}
    except OverflowError as exc:
        raise ValueError("Comparison totals exceed floating-point range") from exc
