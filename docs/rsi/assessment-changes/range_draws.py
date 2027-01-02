"""Bound every original percentile while keeping one common outcome per article."""
from fractions import Fraction

import numpy as np

from editions import need
from crossed_intervals import plans

SCALE = 10_000_000
BLOCKS = 12
MONTHS = 22
UNITS = SCALE * BLOCKS


def primary(values, groups, draws):
    """Sum block weights before minimizing within each manuscript."""
    writers, periods = plans(draws, False)
    blocks, n, k, _ = values.shape
    need(blocks == BLOCKS and len(groups) == n == 230)
    need(int(np.abs(values).max())*blocks*MONTHS*n < 2**53)
    flat = np.ascontiguousarray(values.reshape(blocks, -1), dtype=np.float64)
    result = np.empty((draws, k, 2), dtype=np.int64)
    counts = np.empty(draws, dtype=np.int64)
    for i in range(0, draws, 64):
        part = slice(i, i+64)
        times = periods[part, groups]
        counts[part] = times.sum(axis=1)
        joint = (writers[part] @ flat).reshape(len(times), n, k, 2)
        for side, extreme in enumerate((np.minimum, np.maximum)):
            chosen = extreme(joint[..., 0], joint[..., 1])
            result[part, :, side] = np.einsum("ij,ijk->ik", times, chosen)
    need(np.all(counts > 0))
    return counts, result


def verify(values, groups, expected, draws):
    """Resample by literal index. Use the sum and absolute difference identity.

    Take the absolute value before grouping by month. Even within one month,
    the outcome on one article need not match another.
    """
    n, bounds = expected
    labels, freq = np.unique(groups, return_counts=True)
    need(labels.tolist() == list(range(MONTHS)))
    order = np.argsort(groups)
    heads = np.r_[0, np.cumsum(freq)[:-1]]
    level = np.add.reduceat(values.sum(axis=3)[:, order], heads, axis=1)
    gap = (values[..., 0] - values[..., 1])[:, order]
    rng = np.random.Generator(np.random.PCG64(331701))
    columns = rng.integers(12, size=(draws, 12), dtype=np.int64)
    rows = rng.integers(22, size=(draws, 22), dtype=np.int64)
    need(np.array_equal(freq[rows].sum(axis=1), n))
    for j in range(0, draws, 32):
        s = slice(j, j+32)
        chosen = columns[s]
        mid = level[chosen].sum(axis=1)
        difference = gap[chosen[:, 0]]
        for index in range(1, BLOCKS):
            difference += gap[chosen[:, index]]
        spread = np.add.reduceat(np.abs(difference), heads, axis=1)
        positions = np.arange(len(chosen))[:, None]
        for table, sign in ((mid, 1), (spread, -1)):
            actual = table[positions, rows[s]].sum(axis=1)
            need(np.array_equal(actual, bounds[s, :, 1] + sign*bounds[s, :, 0]),
                 "different resampled extrema")


def interval(terms, counts, tail):
    """Interpolate exact rationals. Check ranks by integer cross products."""
    need(terms.ndim == counts.ndim == 1 and len(terms) == len(counts) > 1)
    need(tail in (40, 80) and int(counts.min()) > 0)
    need(int(np.abs(terms).max()) * int(counts.max()) < 2**63)
    approximate = terms / counts
    def value(rank):
        index = np.argpartition(approximate, rank)[rank]
        lhs = terms * counts[index]
        rhs = counts * terms[index]
        if not (np.count_nonzero(lhs < rhs) <= rank < np.count_nonzero(lhs <= rhs)):
            # Rare tie between unequal rational values after conversion to floats.
            return sorted(Fraction(int(a), int(b)*UNITS)
                          for a, b in zip(terms, counts, strict=True))[rank]
        return Fraction(int(terms[index]), int(counts[index])*UNITS)

    def limit(a):
        left, fraction = divmod((len(terms)-1)*a, tail)
        return ((tail-fraction)*value(left) + fraction*value(left+1)) / tail
    return limit(1), limit(tail-1)
