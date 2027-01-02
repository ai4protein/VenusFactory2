"""Cross writing histories with calendar months. The two fields share every draw."""
from __future__ import annotations

import numpy as np

from source import require, SUBJECTS
import alert_contrasts as plan
import alert_aggregate as tables


N = 50_000
BLOCKS, MONTHS = 9, 30


def schedule(count, circular):
    require(type(count) is int and count > 0 and type(circular) is bool)
    rng = np.random.Generator(np.random.PCG64(361702 if circular else 361701))
    authors = rng.integers(0, BLOCKS, (count, BLOCKS), dtype=np.int64)
    dates = rng.integers(0, MONTHS, (count, 10 if circular else MONTHS), dtype=np.int64)
    if circular:
        dates = ((dates[:, :, None]+np.arange(3)) % MONTHS).reshape(count, MONTHS)
    return authors, dates


def multiplicity(indices):
    n, k = indices.shape
    bins = np.zeros((n, k), dtype=np.int64)
    np.add.at(bins, (np.arange(n)[:, None], indices), 1)
    require(np.all(bins.sum(axis=1) == k))
    return bins


def array(series, contrasts):
    require(len(series) == MONTHS)
    sizes = np.array([month["fixed"]["n"] for month, _ in series], dtype=np.int64)
    require(np.all((0 <= sizes) & (sizes <= 16)) and sizes.sum() > 0)
    return sizes, np.array([[[test.sums(month, b) for test in contrasts] for month, _ in series]
                            for b in range(BLOCKS)], dtype=np.int64)


def draws(count, circular, sample):
    a, m = schedule(count, circular)
    history, calendar = multiplicity(a), multiplicity(m)
    keep = np.ones(count, dtype=bool)
    for sizes, _ in sample.values():
        keep &= calendar @ sizes > 0
    return history[keep], calendar[keep], int(count-int(keep.sum()))


def resample(history, calendar, sample, scales):
    sizes, values = sample
    n = len(history)
    require(n == len(calendar) and n > 0)
    # Every integer product and sum here lies below 2**53. Only division rounds.
    require(int(np.max(np.abs(values)))*BLOCKS*MONTHS < 2**53)
    raw = values.reshape(BLOCKS*MONTHS, -1).astype(np.float64)
    norm = (BLOCKS*(calendar @ sizes)).astype(np.float64)
    require(np.all(norm > 0))
    result = np.empty((n, len(scales)), dtype=np.float64)
    for j in range(0, n, 2048):
        portion = slice(j, j+2048)
        weights = (history[portion, :, None]*calendar[portion, None, :]).reshape(-1, BLOCKS*MONTHS)
        result[portion] = (weights.astype(np.float64) @ raw)/(norm[portion, None]*scales)
    require(np.all(np.isfinite(result)))
    return np.quantile(result, [0.025, 0.975], axis=0, method="linear")


def omissions(sizes, values, scale):
    n = int(sizes.sum())
    total = int(values.sum())
    writers = values.sum(axis=1)
    monthly = values.sum(axis=0)
    without = (total-writers)/((BLOCKS-1)*n*scale)
    eligible = (sizes > 0) & (sizes < n)
    require(np.any(eligible))
    periods = (total-monthly[eligible])/(BLOCKS*(n-sizes[eligible])*scale)
    return dict(blocks_better=int((writers > 0).sum()), blocks_tied=int((writers == 0).sum()),
                drop_block_low=float(without.min()), drop_block_high=float(without.max()),
                drop_month_low=float(periods.min()), drop_month_high=float(periods.max()))


def estimates(samples, count=N):
    require(set(samples) == set(SUBJECTS))
    tests = plan.contrasts()
    scales = np.array([c.scale for c in tests], dtype=np.float64)
    selected = [j for j, t in enumerate(tests) if t.sensitivity]
    matrix = {s: array(data, tests) for s, data in samples.items()}
    b, m, empty = draws(count, False, matrix)
    u, v, absent = draws(count, True, matrix)
    result = {}
    for field in SUBJECTS:
        sizes, values = matrix[field]
        means = values.sum(axis=(0, 1))/(BLOCKS*sizes.sum()*scales)
        ends = resample(b, m, matrix[field], scales)
        roll = resample(u, v, (sizes, values[:, :, selected]), scales[selected])
        numbers = {}
        for j, test in enumerate(tests):
            record = dict(point=float(means[j]), low=float(ends[0, j]), high=float(ends[1, j]))
            if j in selected:
                k = selected.index(j)
                record.update(circular_low=float(roll[0, k]), circular_high=float(roll[1, k]),
                              **omissions(sizes, values[:, :, j], test.scale))
            numbers[test.name] = record
        result[field] = numbers
    return result, dict(draws=count, omitted=empty, circular_omitted=absent)
