"""Paired uncertainty for means of path-by-journal differences.

A cell is one within-journal mean difference for one path. Each path and
journal has equal weight. The entire ordered mapping is one comparison
family. These approximate intervals condition on the training sample and
realized procedures. Resampling cannot create new independent lineages.
"""
from __future__ import annotations

from collections.abc import Mapping
from math import isfinite
from numbers import Integral, Real

import numpy as np


# Memory scales with a small batch of metrics and resamples. In particular
# no array of shape (draws, metrics, paths, journals) is materialized.
_METRICS = 8
_BATCH = 256


def _counts(rng, size, units):
    """Each row is an independent with-replacement sample of the axis."""
    ids = rng.integers(units, size=(size, units), dtype=np.int64)
    ids += np.arange(size, dtype=np.int64)[:, None] * units
    return np.bincount(ids.ravel(), minlength=size*units).reshape(size, units).astype(float)


def _replicates(matrices, seed, draws):
    # Reinitializing the two independent PCG64 streams for each metric batch
    # keeps identical paired indices across batches, including the last one.
    row_rng, col_rng = (np.random.Generator(np.random.PCG64(s))
                        for s in np.random.SeedSequence(seed).spawn(2))
    k, paths, journals = matrices.shape
    means = np.empty((k, draws))
    for start in range(0, draws, _BATCH):
        n = min(draws-start, _BATCH)
        row = _counts(row_rng, n, paths)
        col = _counts(col_rng, n, journals)
        # The outer product of the two multiplicities gives cell counts.
        partial = np.einsum("bp,kpj->bkj", row, matrices, optimize=False)
        sums = np.einsum("bkj,bj->kb", partial, col, optimize=False)
        means[:, start:start+n] = sums / (paths*journals)
    return means


def _matrix(value, name, shape):
    x = np.asarray(value)
    if (x.ndim != 2 or min(x.shape) < 2 or x.dtype.kind not in "iuf"
            or (shape is not None and x.shape != shape)):
        raise ValueError(f"{name}: expected a matching real paths x journals matrix")
    x = np.asarray(x, dtype=np.float64, order="C")
    if not np.isfinite(x).all():
        raise ValueError(f"{name}: nonfinite paired difference")
    return x


def _leave(x, offset, axis):
    means = x.mean(axis=axis)
    deleted = offset + (means.sum()-means)/(len(means)-1)
    return [float(deleted.min()), float(deleted.max())]


def _describe(matrix):
    # Subtracting the first entry preserves exactly constant contrasts,
    # including decimal values whose direct sample mean may round away.
    offset = float(matrix[0, 0])
    x = matrix - offset
    pos, neg = int((matrix > 0).sum()), int((matrix < 0).sum())
    info = dict(mean=offset+float(x.mean()), positive=pos, negative=neg,
                zero=int(matrix.size)-pos-neg, leave_one_path=_leave(x, offset, 1),
                leave_one_journal=_leave(x, offset, 0))
    return info, x


def _bounds(mean, radius):
    bounds = [mean-radius, mean+radius]
    if not all(map(isfinite, bounds)):
        raise ValueError("Interval exceeds floating-point range")
    return bounds


def summarize(contrasts, seed, draws=60000, level=0.95):
    """Return JSON-safe intervals in the input difference units.

    For each contrast k, s_k is the sample SD of its crossed bootstrap
    means. The marginal critical value is the linear level quantile of
    abs(mean*_k - mean_k) / s_k. The simultaneous critical value uses the
    maximum of these statistics within each paired draw. Both intervals
    are symmetric about the observed mean. A zero SD excludes the metric
    from the maximum and gives inferable=False with null intervals, even
    if the observed difference is strictly positive. Counts describe
    cells of the input, not independent tests or resampled means.
    """
    if not isinstance(contrasts, Mapping) or not contrasts or any(
            not isinstance(k, str) or not k.strip() for k in contrasts):
        raise ValueError("Expected a nonempty mapping with named contrasts")
    if (isinstance(seed, bool) or not isinstance(seed, Integral) or seed < 0
            or isinstance(draws, bool) or not isinstance(draws, Integral) or draws < 2
            or not isinstance(level, Real) or not 0 < level < 1):
        raise ValueError("Expected a nonnegative seed, at least two draws and 0 < level < 1")
    seed, draws, level = int(seed), int(draws), float(level)
    keys, reports, shape = list(contrasts), {}, None
    maxima = np.zeros(draws)
    usable = 0
    with np.errstate(over="raise", invalid="raise", divide="raise"):
        for start in range(0, len(keys), _METRICS):
            names = keys[start:start+_METRICS]
            matrices = []
            for key in names:
                x = _matrix(contrasts[key], key, shape)
                shape = x.shape
                reports[key], shifted = _describe(x)
                matrices.append(shifted)
            samples = _replicates(np.stack(matrices), seed, draws)
            for key, matrix, values in zip(names, matrices, samples):
                info = reports[key]
                se = float(values.std(ddof=1)) if values.min() != values.max() else 0.
                info.update(se=se, inferable=se > 0, marginal=None, adjusted=None)
                if not se:
                    continue
                usable += 1
                z = np.abs(values - matrix.mean()) / se
                np.maximum(maxima, z, out=maxima)
                critical = float(np.quantile(z, level, method="linear"))
                info["marginal"] = _bounds(info["mean"], se*critical)
    critical = float(np.quantile(maxima, level, method="linear")) if usable else None
    for info in reports.values():
        if info["inferable"]:
            info["adjusted"] = _bounds(info["mean"], info["se"]*critical)
    return dict(seed=seed, draws=draws, level=level, paths=int(shape[0]),
                journals=int(shape[1]), critical=critical, inferable_count=usable,
                contrasts=reports)
