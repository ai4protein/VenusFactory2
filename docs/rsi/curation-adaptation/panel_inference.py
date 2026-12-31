"""Exact integer weighting and crossed percentile intervals.

The only random quantities here are common resampling indices. No normal
approximation or floating point comparison affects a directional decision.
"""
from dataclasses import dataclass
from fractions import Fraction
from math import lcm
import numpy as np

from decision_trace import need
from paired_comparisons import TESTS, SECTIONS, UNITS

PANELS = {"same": (108, 49, 250512), "other": (118, 55, 250513)}
WRITERS, WRITER_SEED = 12, 250511
DRAWS = 50_000
ORDER = (39, 1250, 48749)
VARIATION = ("writers", "journals", "both")


def number(a, d):
    return float(Fraction(int(a), int(d)))


def draw(n, seed, size=DRAWS):
    return np.random.Generator(np.random.PCG64(seed)).integers(0, n, (size, n), dtype=np.int64)


def frequency(indices):
    need(indices.ndim == 2 and indices.dtype == np.int64)
    b, n = indices.shape
    need(b >= 1 and n >= 1 and 0 <= indices.min() and indices.max() < n)
    counts = np.bincount((indices + np.arange(b, dtype=np.int64)[:, None] * n).ravel(),
                         minlength=b * n).reshape(b, n)
    need((counts.sum(axis=1) == n).all())
    return counts.astype(np.int64)


@dataclass(frozen=True, slots=True)
class Frame:
    """Column order follows the sealed article roster. Journal groups use ascending indices."""

    name: str
    venues: tuple
    overlaps: tuple

    def __post_init__(self):
        need(self.name in PANELS)
        n, m, _ = PANELS[self.name]
        need(type(self.venues) is type(self.overlaps) is tuple and len(self.venues) == len(self.overlaps) == n)
        need(all(type(x) is int and x >= 0 for x in self.venues) and len(set(self.venues)) == m)
        need(all(type(x) is bool for x in self.overlaps))
        need(len(self.partitions(True)) > 1)

    def partitions(self, sensitivity=False):
        groups = {}
        for j, (v, hit) in enumerate(zip(self.venues, self.overlaps, strict=True)):
            if not sensitivity or not hit:
                groups.setdefault(v, []).append(j)
        return tuple(tuple(groups[v]) for v in sorted(groups))

    def cells(self, values, sensitivity=False):
        need(type(sensitivity) is bool)
        need(values.dtype == np.int64 and values.ndim == 3 and values.shape[:2] == (WRITERS, len(self.venues)))
        need(values.shape[2] > 0 and -4 * UNITS <= values.min() and values.max() <= 4 * UNITS)
        parts = self.partitions(sensitivity)
        factor = lcm(*(len(q) for q in parts))
        # The largest term of any single draw cannot exceed this conservative limit.
        need(WRITERS * len(parts) * factor * 4 * UNITS < 2 ** 62)
        matrix = np.stack([values[:, g, :].sum(axis=1) * (factor // len(g)) for g in parts], axis=1)
        return matrix, factor * UNITS

    def means(self, values, sensitivity=False):
        frame, scale = self.cells(values, sensitivity)
        return frame.sum(axis=(0, 1)), scale * frame.shape[0] * frame.shape[1]

    def indices(self):
        _, m, seed = PANELS[self.name]
        return draw(WRITERS, WRITER_SEED), draw(m, seed)


def bootstrap(cells, indices, stride=500):
    """Both axes use the very same draws as the two marginal experiments."""
    writers, journals = (frequency(a) for a in indices)
    n, m, columns = cells.shape
    need(cells.dtype == np.int64 and writers.shape[1] == n and journals.shape[1] == m)
    need(len(writers) == len(journals) and type(stride) is int and stride > 0)
    need(max(abs(int(cells.min())), abs(int(cells.max()))) * n * m < 2 ** 62)
    one = writers @ cells.sum(axis=1)
    two = journals @ cells.sum(axis=0)
    both = np.empty_like(one)
    for pos in range(0, len(writers), stride):
        take = slice(pos, pos + stride)
        weights = writers[take, :, None] * journals[take, None, :]
        both[take] = weights.reshape(-1, n * m) @ cells.reshape(n * m, columns)
    return one, two, both


def intervals(series, divisor):
    need(series.shape == (DRAWS, len(TESTS)) and series.dtype == np.int64)
    selected = np.partition(series, ORDER, axis=0)[list(ORDER)]
    return [{"familywise_lower": number(a, divisor), "lower95": number(b, divisor),
             "upper95": number(c, divisor), "positive_bound": bool(a > 0)}
            for a, b, c in selected.T]


def omitted(cells, unit):
    n, m, _ = cells.shape
    full = cells.sum(axis=(0, 1))
    choices = ((full - cells.sum(axis=1), (n - 1) * m * unit),
               (full - cells.sum(axis=0), n * (m - 1) * unit))
    return [[dict(low=number(lo, den), high=number(hi, den), positive=bool(lo > 0))
             for lo, hi in zip(v.min(axis=0), v.max(axis=0), strict=True)] for v, den in choices]


def analyze(frame, effects):
    need(effects.shape[-1] == len(TESTS))
    cells, unit = frame.cells(effects)
    samples = bootstrap(cells, frame.indices())
    total = cells.sum(axis=(0, 1))
    denominator = cells.shape[0] * cells.shape[1] * unit
    restricted, alt = frame.means(effects, True)
    missing = omitted(cells, unit)
    limits = {v: intervals(x, denominator) for v, x in zip(VARIATION, samples, strict=True)}
    rows = []
    for k, test in enumerate(TESTS):
        positive = total[k] > 0
        adequate = not test.threshold or int(total[k]) * 200 >= denominator
        survives = (positive and adequate and restricted[k] > 0 and
                    all(values[k]["positive_bound"] for values in limits.values()) and
                    all(values[k]["positive"] for values in missing))
        rows.append(dict(group=test.group, test=test.name, estimate=number(total[k], denominator),
                         point_numerator=int(total[k]), point_denominator=int(denominator),
                         sufficient_magnitude=bool(adequate and positive),
                         sensitivity=number(restricted[k], alt),
                         zero_or_sign_change=bool(int(total[k]) * int(restricted[k]) <= 0),
                         drop_writer=missing[0][k], drop_journal=missing[1][k],
                         **{v: limits[v][k] for v in VARIATION}, qualifies=bool(survives)))
    parts = frame.partitions(True)
    return dict(name=frame.name, writers=WRITERS, pairs=len(frame.venues), venues=len(frame.partitions()),
                retained_pairs=sum(map(len, parts)), retained_venues=len(parts), rows=rows), samples


def judge(panels):
    need(len(panels) == 2 and {r["name"] for r in panels} == set(PANELS))
    success = dict.fromkeys(SECTIONS, True)
    for panel in panels:
        for row, test in zip(panel["rows"], TESTS, strict=True):
            need(row["test"] == test.name and row["group"] == test.group and type(row["qualifies"]) is bool)
            success[test.group] &= row["qualifies"]
    success["persistence"] &= success["succession"] and success["history"]
    success["all"] = all(success.values())
    return success
