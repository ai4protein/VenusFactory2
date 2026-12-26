"""Verify one year and one endpoint family of the lineage bootstrap.

The four calls share the 84-contrast correction, but each starts a fresh
random stream. No fitted program, receipt, panel or primary scorer is loaded.
"""
from fractions import Fraction
from hashlib import sha256
from math import isfinite

from scripts.evidence_lab.check_operator_bootstrap import _replicates


_PATHS = 12
_FAMILY = 84
_TAIL = 40 * _FAMILY  # two-sided 0.05 / 84
_DESIGNS = {
    1_440_000: (31, 60, 100),
    1_013_760_000: (11, 10, 16),
}


def _numeric(x):
    return type(x) is int or (type(x) is float and isfinite(x))


def _validate(columns, unit, summary, draws):
    if type(draws) is not int or draws < 1:
        raise ValueError("Expected a positive integer draw count")
    if type(unit) is not int or unit not in _DESIGNS:
        raise ValueError("Unknown lineage unit")
    count, minimum, maximum = _DESIGNS[unit]
    if (type(columns) is not dict or len(columns) != count
            or type(summary) is not dict or columns.keys() != summary.keys()):
        raise ValueError(f"Expected {count} paired contrasts with matching summaries")
    n = None
    for key, rows in columns.items():
        if type(key) is not str or not key or type(rows) is not list or len(rows) != _PATHS:
            raise ValueError("Expected a named matrix of twelve paths")
        for row in rows:
            if (type(row) is not list or not minimum <= len(row) <= maximum
                    or n is not None and len(row) != n or any(type(v) is not int for v in row)):
                raise ValueError(f"Invalid paired integer matrix for {key}")
            n = len(row)
        record = summary[key]
        if type(record) is not dict or not _numeric(record.get("pp")):
            raise ValueError(f"Invalid point estimate for {key}")
        bounds = record.get("adjusted")
        if (type(bounds) is not list or len(bounds) != 2
                or not all(map(_numeric, bounds)) or bounds[0] > bounds[1]):
            raise ValueError(f"Invalid adjusted interval for {key}")
        counts = [record.get(field) for field in ("positive", "zero", "negative")]
        if any(type(x) is not int or x < 0 for x in counts) or sum(counts) != draws:
            raise ValueError(f"Invalid draw counts for {key}")
        if type(record.get("draw_sha256")) is not str:
            raise ValueError(f"Missing draw hash for {key}")
    return n


def _endpoints(ordered):
    """Interpolate at equal distances from each endpoint of the sorted draws."""
    i, remainder = divmod(len(ordered) - 1, _TAIL)
    j = i + int(remainder != 0)
    weight = Fraction(remainder, _TAIL)
    low = ordered[i] + weight * (ordered[j] - ordered[i])
    high = ordered[-1-i] + weight * (ordered[-1-j] - ordered[-1-i])
    return low, high


def verify(columns, unit, summary, draws=24000):
    """Reproduce signed draw hashes, signs, means and adjusted intervals.

    The independent subset-sum sampler uses Random(852013). Each draw crosses
    twelve sampled paths with n sampled groups or sets and reuses both index
    samples across every contrast. Hashes cover the raw sums in draw order.
    """
    n = _validate(columns, unit, summary, draws)
    divisor = _PATHS * n * unit
    samples = _replicates(columns, n, draws)
    max_error = 0.0
    for key, rows in columns.items():
        values = samples[key]
        record = summary[key]
        checksum = sha256()
        for value in values:
            checksum.update(b"%d\n" % value)
        if checksum.hexdigest() != record["draw_sha256"]:
            raise ValueError(f"Draw hash mismatch for {key}")
        positives = sum(x > 0 for x in values)
        zeros = values.count(0)
        if (positives, zeros, draws - positives - zeros) != (
                record["positive"], record["zero"], record["negative"]):
            raise ValueError(f"Draw signs mismatch for {key}")
        values.sort()
        expected = (Fraction(sum(map(sum, rows))), *_endpoints(values))
        supplied = (record["pp"], *record["adjusted"])
        for label, exact, observed in zip(("pp", "lower", "upper"), expected, supplied, strict=True):
            error = abs(float(exact / divisor) - observed)
            if error >= 1e-11:
                raise ValueError(f"{label} mismatch for {key}")
            max_error = max(max_error, error)
    return dict(contrasts=len(columns), paths=_PATHS, groups=n, draws=draws, family=_FAMILY,
                draw_hashes_verified=len(columns), max_abs_error=max_error)
