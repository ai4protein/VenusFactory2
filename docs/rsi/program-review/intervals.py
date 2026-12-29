"""Paired journal sensitivity for the four-round program-review study.

The six limits are conditional on the menus, support and authored policies.
Only journals are resampled. Author lines stay paired in every comparison.
"""

from fractions import Fraction
from math import fsum
from random import Random


SEED = 72191
RESAMPLES = 20_000
LOWER_PROBABILITY = 0.05 / 6
CONTROLS = ("reassigned", "absent")


def _validate(scores, sizes, unit=1):
    if type(unit) is not int or unit < 1:
        raise ValueError("Bad unit")
    if (type(sizes) is not list or len(sizes) != 4
            or any(type(v) is not int or v < 1 for v in sizes)):
        raise ValueError("Expected four positive journal counts")
    if type(scores) is not dict or set(scores) != {"matched", *CONTROLS}:
        raise ValueError("Expected matched, reassigned and absent scores")
    n = sum(sizes)
    for arm in scores.values():
        if type(arm) is not list or len(arm) != 3:
            raise ValueError("Expected three author lines per arm")
        for line in arm:
            if type(line) is not list or len(line) != 5:
                raise ValueError("Expected generations G0 through G4")
            for losses in line:
                if type(losses) is not list or len(losses) != n:
                    raise ValueError("Inconsistent number of journals")
                if any(type(x) not in (int, float, Fraction) or not 0 <= x <= unit or (unit != 1 and type(x) is not int)
                       for x in losses):
                    raise ValueError("Expected unscaled finite Brier losses")


def _contrasts(scores):
    """Pair differences within author line and journal before aggregation."""
    matched = scores["matched"]
    for g in range(1, 5):
        yield f"step_{g}", [
            [a - b for a, b in zip(line[g - 1], line[g], strict=True)]
            for line in matched
        ]
    for arm in CONTROLS:
        yield "vs_" + arm, [
            [a-b-c+d if type(a) is int else fsum((a, -b, -c, d)) for a, b, c, d in
             zip(m[1], m[4], control[1], control[4], strict=True)]
            for m, control in zip(matched, scores[arm], strict=True)
        ]


def _lower(samples):
    """Linear interpolation at (B - 1) * p on zero-indexed order statistics."""
    samples.sort()
    k, r = divmod(RESAMPLES - 1, 120)
    return ((120-r)*samples[k] + r*samples[k+1])/120


def summarize(scores, sizes, unit=1):
    """Return four adjacent gains and two matched-minus-control G1-G4 gains.

    Supply arm -> line -> generation -> journal losses in [0, 1]. Each
    flattened vector, or integer loss numerator with supplied unit, must follow the same journal order in four contiguous
    groups of lengths sizes. All gains and lower bounds use Brier x 10,000.
    A positive gain means less loss. omit[i] drops line i from both arms.
    """
    _validate(scores, sizes, unit)
    total = sum if unit != 1 else fsum
    n = sum(sizes)
    scale = 10_000 / (3 * n * unit)
    contrasts, totals = {}, []
    for name, rows in _contrasts(scores):
        # Sum the three lines per journal. Divide by three after resampling.
        combined = [total(triple) for triple in zip(*rows, strict=True)]
        totals.append(combined)
        contrasts[name] = {
            "mean": total(combined) * scale,
            "lines": [total(row) * 10_000 / (n * unit) for row in rows],
            "omit": [total(x for j, row in enumerate(rows) if i != j for x in row)
                     * 10_000 / (2 * n * unit) for i in range(3)],
        }

    # Each stratum contributes its original count, preserving journal weights.
    bins = []
    for size in sizes:
        bins.extend([(len(bins), size)] * size)
    draw = Random(SEED).randrange
    distributions = [[] for _ in totals]
    for _ in range(RESAMPLES):
        indices = [start + draw(size) for start, size in bins]
        for row, samples in zip(totals, distributions, strict=True):
            samples.append(total(map(row.__getitem__, indices)))
    for result, samples in zip(contrasts.values(), distributions, strict=True):
        result["lower"] = _lower(samples) * scale
    return {
        "contrasts": contrasts,
        "sustained": all(row["lower"] > 0 for row in contrasts.values()),
        "stable": all(x > 0 for arm in CONTROLS for x in contrasts["vs_" + arm]["omit"]),
        "seed": SEED,
        "resamples": RESAMPLES,
        "lower_probability": LOWER_PROBABILITY,
        "sizes": sizes.copy(),
    }
