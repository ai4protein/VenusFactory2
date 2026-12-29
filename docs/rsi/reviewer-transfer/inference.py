"""Journal-paired inference conditional on three fixed author lines."""
from random import Random


_ARMS = ("matched", "reassigned", "absent")
_FIXED = ("ridge", "shrunk", "random")
_DRAWS = 20_000


def _require(condition):
    if not condition:
        raise ValueError("Invalid paired loss panel or resampling parameters")


def _validate(losses, fixed, unit, seed, family):
    _require(type(unit) is int and unit > 0 and type(seed) is int)
    _require(type(family) is int and family > 0)
    _require(type(losses) is dict and set(losses) == set(_ARMS))
    _require(type(fixed) is dict and set(fixed) == set(_FIXED))
    _require(type(fixed["ridge"]) is list and len(fixed["ridge"]) >= 2)
    n = len(fixed["ridge"])

    def check_row(row):
        _require(type(row) is list and len(row) == n)
        _require(all(type(x) is int and x >= 0 for x in row))

    for row in fixed.values():
        check_row(row)
    for arm in losses.values():
        _require(type(arm) is list and len(arm) == 3)
        for line in arm:
            _require(type(line) is list and len(line) == 5)
            for row in line:
                check_row(row)
    return n


def _differences(losses, fixed):
    """Yield three vectors of unscaled gains for each comparison."""
    def minus(x, y):
        return [a - b for a, b in zip(x, y, strict=True)]

    matched = losses["matched"]
    for g in range(1, 5):
        yield f"step_{g}", [minus(line[g-1], line[g]) for line in matched]
    yield "g0_g4", [minus(line[0], line[4]) for line in matched]
    for arm in _ARMS[1:]:
        yield "vs_" + arm, [
            minus(minus(m[1], m[4]), minus(c[1], c[4]))
            for m, c in zip(matched, losses[arm], strict=True)
        ]
    for name in _FIXED:
        yield "vs_" + name, [minus(fixed[name], line[4]) for line in matched]


def summarize(losses, fixed, unit, seed, family=20):
    """One-sided lower bounds on Brier reductions multiplied by 10,000.

    Journal positions must match throughout. Each bootstrap draw resamples
    whole journals in the same order across all arms, lines and generations.
    Omit entries follow line order. Journal omissions give the two extremes.
    Signs use exact integers; only reported magnitudes are converted to floats.
    """
    n = _validate(losses, fixed, unit, seed, family)
    denominator = 3 * n * unit
    contrasts = {}
    columns = []
    for name, rows in _differences(losses, fixed):
        sums = list(map(sum, rows))
        total = sum(sums)
        journals = list(map(sum, zip(*rows, strict=True)))
        columns.append(journals)
        contrasts[name] = {
            "mean": total * 10000 / denominator,
            "positive": total > 0,
            "lines": [x * 10000 / (n * unit) for x in sums],
            "omit": [(total - x) * 10000 / (2 * n * unit) for x in sums],
            "omit_journal": [(total - x) * 10000 / (3 * (n-1) * unit)
                             for x in (max(journals), min(journals))],
        }

    rng = Random(seed)
    samples = [[] for _ in columns]
    for _ in range(_DRAWS):
        indices = [rng.randrange(n) for _ in range(n)]
        for col, sample in zip(columns, samples, strict=True):
            sample.append(sum(map(col.__getitem__, indices)))

    # Rank (draws - 1) * 0.05 / family. Interpolate between integer
    # journal sums before division, preserving the sign at the boundary.
    q = 20 * family
    rank, remainder = divmod(_DRAWS - 1, q)
    for result, sample in zip(contrasts.values(), samples, strict=True):
        sample.sort()
        lower = sample[rank] * (q - remainder) + sample[rank + 1] * remainder
        result["lower"] = lower * 10000 / (q * denominator)
        result["lower_positive"] = lower > 0

    return {"journals": n, "resamples": _DRAWS, "seed": seed, "family": family,
            "lower_probability": 1 / q, "contrasts": contrasts}
