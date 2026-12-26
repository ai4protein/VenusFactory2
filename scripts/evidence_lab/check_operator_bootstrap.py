"""Independent integer verification of paired path-by-group bootstrap summaries."""
from __future__ import annotations

from fractions import Fraction
from hashlib import sha256
from math import isfinite
from operator import itemgetter
from random import Random


def _number(value):
    return type(value) is int or type(value) is float and isfinite(value)


def _validate(columns, unit, summary, draws):
    if not _number(unit) or unit <= 0 or type(draws) is not int or draws < 1:
        raise ValueError("Invalid scale or draw count")
    if (type(columns) is not dict or len(columns) not in (10, 13)
            or type(summary) is not dict or set(summary) != set(columns)):
        raise ValueError("Expected one summary for each of 10 or 13 contrasts")
    n = None
    for key, matrix in columns.items():
        if type(key) is not str or type(matrix) is not list or len(matrix) != 12:
            raise ValueError("Expected a named contrast with 12 paths")
        for row in matrix:
            if (type(row) is not list or not 50 <= len(row) <= 320
                    or n is not None and len(row) != n or any(type(v) is not int for v in row)):
                raise ValueError(f"Invalid paired integer matrix for {key}")
            n = len(row)
        record = summary[key]
        if type(record) is not dict or not _number(record.get("pp")):
            raise ValueError(f"Invalid point estimate for {key}")
        interval = record.get("adjusted")
        if (type(interval) is not list or len(interval) != 2
                or not all(map(_number, interval)) or interval[0] > interval[1]):
            raise ValueError(f"Invalid interval for {key}")
        counts = [record.get(field) for field in ("positive", "zero", "negative")]
        if any(type(c) is not int or c < 0 for c in counts) or sum(counts) != draws:
            raise ValueError(f"Invalid draw counts for {key}")
        if type(record.get("draw_sha256")) is not str:
            raise ValueError(f"Missing draw hash for {key}")
    return n


def _subsets(rows):
    """Entry m sums the selected subset of six paths, column by column."""
    sums = [(0,)*len(rows[0])]
    for row in rows:
        additions = [tuple(map(int.__add__, base, row)) for base in sums]
        sums.extend(additions)
    return sums


def _parts(sample):
    """Represent the multiplicities of 12 sampled paths by weighted subsets."""
    parts = []
    for start in (0, 6):
        counts = [sample.count(i) for i in range(start, start+6)]
        for bit in range(max(counts).bit_length()):
            mask = sum(((c >> bit) & 1) << i for i, c in enumerate(counts))
            if mask:
                parts.append((64*(start//6) + mask, 1 << bit))
    return parts


def _replicates(columns, n, draws):
    # Subset sums are local to each contrast. No shared numeric encoding.
    out = {key: [] for key in columns}
    tables = [(_subsets(rows[:6]) + _subsets(rows[6:]), out[key])
              for key, rows in columns.items()]
    rng = Random(852013)
    for _ in range(draws):
        parts = _parts([rng.randrange(12) for _ in range(12)])
        take = itemgetter(*(rng.randrange(n) for _ in range(n)))
        for table, values in tables:
            values.append(sum(weight * sum(take(table[mask])) for mask, weight in parts))
    return out


def _quantile(ordered, numerator):
    # Tail probabilities are 1/1840 and 1839/1840 for a two-sided family of 46.
    lo, rem = divmod((len(ordered)-1)*numerator, 1840)
    left = ordered[lo]
    if rem == 0:
        return Fraction(left)
    return left + Fraction((ordered[lo+1]-left)*rem, 1840)


def verify(columns, unit, summary, draws=24000):
    """Recompute all paired draws for one matrix family and reject any mismatch.

    Each invocation starts a fresh random stream. Hashes cover signed integer
    sums before sorting or scaling, including a final line feed.
    """
    n = _validate(columns, unit, summary, draws)
    divisor = 12*n*Fraction(unit)
    totals = _replicates(columns, n, draws)
    error = 0.0
    for key, rows in columns.items():
        values = totals[key]
        report = summary[key]
        digest = sha256("".join(f"{v}\n" for v in values).encode("ascii")).hexdigest()
        if digest != report["draw_sha256"]:
            raise ValueError(f"Draw hash mismatch for {key}")
        if (values.count(0) != report["zero"]
                or sum(x > 0 for x in values) != report["positive"]
                or sum(x < 0 for x in values) != report["negative"]):
            raise ValueError(f"Draw signs mismatch for {key}")
        values.sort()
        truth = [sum(map(sum, rows)), _quantile(values, 1), _quantile(values, 1839)]
        for label, value, actual in zip(("pp", "lower", "upper"), truth,
                                        (report["pp"], *report["adjusted"]), strict=True):
            delta = abs(float(value/divisor) - actual)
            if delta >= 1e-11:
                raise ValueError(f"{label} mismatch for {key}")
            error = max(error, delta)
    return dict(contrasts=len(columns), paths=12, groups=n, draws=draws, family=46,
                draw_hashes_verified=len(columns), max_abs_error=error)
