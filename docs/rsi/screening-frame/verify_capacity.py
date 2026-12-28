"""Independent checks of anonymous journal counts and precision scenarios.

The year counts can establish capacity conditional on the supplied groups.
They do not establish article identity, journal identity or independence.
"""

from itertools import accumulate, combinations
from math import ceil, erfc, isclose, sqrt


_PARTS = ("fit", "development", "calibration", "evaluation")
_QUOTAS = (24, 48, 96, 192)
_SD = ("0.04", "0.08", "0.12", "0.16")


def _require(condition, location):
    if not condition:
        raise ValueError("Invalid capacity input or result at " + location)


def _keys(row, fields, location):
    _require(type(row) is dict and row.keys() == set(fields), location)


def _integer(actual, expected, location):
    _require(type(actual) is int and actual == expected, location)


def _capacity(journal, location):
    _require(type(journal) is list and journal, location)
    last = 1799
    sizes = []
    for pair in journal:
        _require(type(pair) in (list, tuple) and len(pair) == 2, location)
        year, size = pair
        _require(type(year) is int and last < year <= 2026, location + ".year")
        _require(type(size) is int and size > 0, location + ".count")
        sizes.append(size)
        last = year

    totals = list(accumulate(sizes))
    all_papers = totals[-1]
    # Each pair of cuts identifies one simultaneous allocation. Any unused
    # years between intervals can be absorbed into an adjacent interval.
    third = max((min(a, b-a, all_papers-b)
                 for a, b in combinations(totals[:-1], 2)), default=0)
    return all_papers, 3*third


def _upper_quantile(tail):
    """Invert the standard normal survival function independently."""
    low, high = 0.0, 10.0
    for _ in range(60):
        mid = (low + high) / 2
        if erfc(mid / sqrt(2)) / 2 > tail:
            low = mid
        else:
            high = mid
    return (low + high) / 2


def _scenarios(plan, capacities, multiplier, location):
    _keys(plan, map(str, _QUOTAS), location)
    for quota in _QUOTAS:
        cell = plan[str(quota)]
        path = f"{location}.{quota}"
        _keys(cell, ("units", "positions", "needed", "detectable"), path)
        units = sum(n >= quota for n in capacities)
        _integer(cell["units"], units, path + ".units")
        _integer(cell["positions"], quota * units, path + ".positions")
        for label in ("needed", "detectable"):
            _keys(cell[label], _SD, path + "." + label)
        for sd in _SD:
            squared = float(sd)**2 * multiplier**2
            required = ceil(squared / 0.02**2)
            _integer(cell["needed"][sd], required, path + ".needed." + sd)
            value = cell["detectable"][sd]
            if units:
                valid = (type(value) in (float, int) and 0 < value <= 1
                         and isclose(value, sqrt(squared / units), rel_tol=1e-10, abs_tol=1e-10))
            else:
                valid = value is None
            _require(valid, path + ".detectable." + sd)


def verify(groups, results) -> None:
    """Verify all partitions. Raise ValueError on malformed or inconsistent input."""
    _keys(groups, _PARTS, "groups")
    _keys(results, _PARTS, "results")
    multiplier = _upper_quantile(0.05 / 8) + _upper_quantile(0.20)
    for part in _PARTS:
        rows = groups[part]
        report = results[part]
        _require(type(rows) is list and type(report) is dict, part)
        _require({"journals", "papers", "regular", "strict"} <= report.keys(), part)
        sizes = [_capacity(row, f"{part}[{i}]") for i, row in enumerate(rows)]
        _integer(report["journals"], len(sizes), part + ".journals")
        _integer(report["papers"], sum(n for n, _ in sizes), part + ".papers")
        for index, label in enumerate(("regular", "strict")):
            _scenarios(report[label], [s[index] for s in sizes], multiplier, part + "." + label)
