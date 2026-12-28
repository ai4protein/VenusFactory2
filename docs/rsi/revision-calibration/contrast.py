"""Descriptive, paired bootstrap summaries of fixed screening comparisons.

Rows are the three author lines, columns are the same ordered journals in
every contrast. Collapse lines with equal weight inside each journal,
then resample journals with equal probability. Intervals are marginal
98.75% percentile intervals conditional on these lines and journals.
There is no inner resampling or allowance for model uncertainty.
"""
from fractions import Fraction
from heapq import heappush, heapreplace
from math import sqrt
from operator import itemgetter
from random import Random


_DRAWS = 20_000
_SEED = 72191
# 0.00625 = 1/160. The upper percentile uses the same index from the top.
_INDEX, _REMAINDER = divmod(_DRAWS - 1, 160)
_TAIL_SIZE = _INDEX + 2


def _publish(numerator, denominator):
    return float(round(Fraction(numerator, denominator), 10))


def _summarize(rows):
    # Binary floats have power-of-two denominators. Retain the exact input
    # values in integer units through sign checks, averaging and resampling.
    unit = max(x.as_integer_ratio()[1] for row in rows for x in row)
    scaled = []
    for row in rows:
        entries = []
        for x in row:
            a, b = x.as_integer_ratio()
            entries.append(a * (unit // b))
        scaled.append(entries)
    journals = tuple(map(sum, zip(*scaled, strict=True)))
    n = len(journals)
    denominator = 3 * unit
    total = sum(journals)
    variance = Fraction(n * sum(x * x for x in journals) - total * total,
                        denominator**2 * n * (n - 1))
    # Removing x changes the mean by (total - n*x)/(n*(n-1)) in these units.
    shift = max(abs(total - n * x) for x in journals)
    summary = dict(
        mean=_publish(total, n * denominator),
        lines=[_publish(sum(row), n * unit) for row in scaled],
        journals=n,
        sd=round(sqrt(variance), 10),
        leave_shift=_publish(shift, n * (n - 1) * denominator),
        positive=sum(x > 0 for x in journals),
        tied=journals.count(0),
        negative=sum(x < 0 for x in journals),
    )
    return journals, n * denominator, summary


def _keep_largest(heap, value):
    if len(heap) < _TAIL_SIZE:
        heappush(heap, value)
    elif value > heap[0]:
        heapreplace(heap, value)


def _endpoint(heap, sign, denominator):
    # Only the two neighboring order statistics enter linear interpolation.
    # The lower-tail heap contains negated sums.
    tail = sorted(heap, reverse=True)
    numerator = (160 - _REMAINDER) * tail[_INDEX] + _REMAINDER * tail[_INDEX + 1]
    return _publish(sign * numerator, 160 * denominator)


def compare(values: dict[str, list[list[float]]]) -> dict:
    """Return paired estimates and diagnostics, rounded to ten decimals.

    Accept finite integer or float differences in [-4, 4]. Each of the
    three rows in each contrast must have the same n >= 2. Caller aligns
    journal positions before passing values. The SD uses divisor n-1.
    leave_shift is the largest absolute change of the mean after deleting
    one journal. Counts are based on unrounded journal differences.
    """
    if type(values) is not dict or not values:
        raise ValueError("Expected named paired contrasts")
    n = None
    jobs = []
    result = {}
    for name, rows in values.items():
        if type(name) is not str or type(rows) is not list or len(rows) != 3:
            raise ValueError("Expected a name and three paired rows")
        for row in rows:
            if type(row) is not list or len(row) < 2:
                raise ValueError("Each row requires at least two journals")
            if n is None:
                n = len(row)
            if len(row) != n:
                raise ValueError("Journal counts must agree across all rows and contrasts")
            if not all(type(x) in (int, float) and -4 <= x <= 4 for x in row):
                raise ValueError("Invalid paired difference")
        journals, denominator, summary = _summarize(rows)
        result[name] = summary
        jobs.append((journals, denominator, summary, [], []))

    # Stream one draw through every contrast. Storing just the 126 largest
    # and smallest sums avoids a draws-by-journals or draws-by-contrasts table.
    rng = Random(_SEED)
    for _ in range(_DRAWS):
        draw = itemgetter(*(rng.randrange(n) for _ in range(n)))
        for journals, _, _, lower, upper in jobs:
            total = sum(draw(journals))
            _keep_largest(lower, -total)
            _keep_largest(upper, total)
    for _, denominator, summary, lower, upper in jobs:
        summary["lower"] = _endpoint(lower, -1, denominator)
        summary["upper"] = _endpoint(upper, 1, denominator)
    return result
