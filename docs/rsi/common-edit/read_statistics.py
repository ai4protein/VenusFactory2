"""Recount the paired intervals and decisions by sampling cells directly in bounded blocks."""
from fractions import Fraction
from hashlib import sha256
from math import lcm

import numpy as np

from literature_http import need, pack


def fingerprint(x):
    return sha256(x.astype("<i8", copy=False).tobytes(order="C")).hexdigest()


def aggregate(raw, group, use):
    codes = sorted({name for name, keep in zip(group, use, strict=True) if keep})
    mapping = {key: [i for i, label in enumerate(group) if label == key and use[i]] for key in codes}
    multiple = lcm(*(len(v) for v in mapping.values()))
    cells = np.zeros((12, len(codes), 60), dtype="int64")
    for k, key in enumerate(codes):
        for idx in mapping[key]:
            cells[:, k] += raw[:, idx] * (multiple // len(mapping[key]))
    return cells, multiple * 80


def indices(n, seed):
    rng = np.random.default_rng(np.random.PCG64(seed))
    return rng.integers(low=0, high=n, size=(50000, n), dtype="int64")


def resample(data, a, b, cap=160):
    """Each draw repeats the selected writer rows and then the selected journal columns."""
    rows, cols = data.sum(axis=1), data.sum(axis=0)
    full = np.empty((3, len(b), 60), dtype="int64")
    for start in range(0, len(a), cap):
        part = slice(start, start + cap)
        x, y = a[part], b[part]
        full[0, part] = rows[x].sum(axis=1)
        full[1, part] = cols[y].sum(axis=1)
        # Index one writer at a time to limit temporary memory.
        joined = np.zeros((len(x), data.shape[1], 60), dtype="int64")
        for w in range(12):
            joined += data[x[:, w]]
        full[2, part] = joined[np.arange(len(y))[:, None], y].sum(axis=1)
    return full


def verify(observed, array, group, omit, endpoint):
    need(endpoint in ("keyword", "title"))
    need(array.dtype == np.int64 and array.shape == (12, len(group), 60) and len(group) == len(omit))
    need(abs(array).max() <= 320)
    cells, unit = aggregate(array, group, [True] * len(group))
    cleaned, clean_unit = aggregate(array, group, [not z for z in omit])
    m = cells.shape[1]
    need(observed["pairs"] == len(group) and observed["groups"] == m and observed["scale"] == unit)
    need(observed["reduced_groups"] == cleaned.shape[1] and observed["reduced_pairs"] == omit.count(False))
    need(observed["endpoint"] == endpoint and len(observed["tests"]) == 60)
    row, col = indices(12, 260611), indices(m, (260612 if endpoint == "keyword" else 260613))
    need(observed["indices"] == [fingerprint(row), fingerprint(col)])
    draws = resample(cells, row, col, min(160, max(4, 15000 // m)))
    need(observed["draws"] == [fingerprint(sample) for sample in draws])
    full = draws.copy()
    full.sort(axis=1)
    den = unit * 12 * m
    first = cells[:6].sum(axis=(0, 1))
    last = cells[6:].sum(axis=(0, 1))
    remaining = cleaned.sum(axis=(0, 1))
    total = first + last
    without = [total - cells.sum(axis=d) for d in (1, 0)]
    keys = {"D2_vs_shared", "J2_vs_shared", "L2_vs_shared", "N_vs_shared", "N_vs_static"}
    met = {}
    for i, original in enumerate(observed["tests"]):
        label, name = original["group"], original["name"]
        strict = name in keys

        def ratio(x, base=den):
            return float(Fraction(int(x), base))

        spans = []
        for block, denom in zip(without, (11 * m * unit, 12 * (m - 1) * unit), strict=True):
            values = block[:, i]
            spans.append(dict(low=ratio(min(values), denom), high=ratio(max(values), denom),
                              positive=bool((values > 0).all())))
        bounds = {}
        for j, tag in enumerate(("writer", "journal", "crossed")):
            series = full[j, :, i]
            bounds[tag] = dict(lower=ratio(series[20]), low95=ratio(series[1250]), high95=ratio(series[-1251]))
        ok = dict(effect=bool(int(total[i]) >= Fraction(den, 200) if strict else total[i] > 0),
                  authors=bool(remaining[i] > 0), unaffected=bool(last[i] > 0),
                  leave_out=all(v["positive"] for v in spans), quantiles=bool((full[:, 20, i] > 0).all()))
        row_value = dict(group=label, name=name, estimate=ratio(total[i]), lower_limit=0.005 if strict else 0.0,
                         first_six=ratio(first[i] * 2), last_six=ratio(last[i] * 2),
                         no_shared_author=ratio(remaining[i], 12 * cleaned.shape[1] * clean_unit),
                         intervals=bounds, omit_writer=spans[0], omit_journal=spans[1],
                         checks=ok, passed=all(ok.values()))
        need(pack(row_value) == pack(original), "paired resampling decision disagrees")
        met.setdefault(label, []).append(all(ok.values()))
    need({k: sum(u) for k, u in met.items()} == observed["passes"])
    need({k: all(u) for k, u in met.items()} == observed["all_passed"])
    return fingerprint(total)
