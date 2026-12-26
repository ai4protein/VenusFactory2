"""Independent exhaustive audit of two-period retrieval policy costs.

The caller supplies calibration and assessment histograms separately.
Returned costs are integer sums over both periods, before normalization.
"""
from __future__ import annotations


METHODS = ("mm", "continue", "x", "xy", "permit", "all")


def _validate(histogram):
    if not histogram or any(type(n) is not int or n < 1 for n in histogram.values()):
        raise ValueError("Expected positive integer multiplicities")


def _retains(rule, x, y):
    """Second decision only, conditional on the trial having started."""
    def position(value):
        return 0 if value < 0 else 2 if value > 0 else 1

    cutoff = rule["cuts"][3*position(x) + position(y)]
    return rule["carry"]*(x-y) > 100*(cutoff-y)


def _period(gain, use):
    """Missed benefit when declining, incurred harm when using."""
    return max(0, -gain) if use else max(0, gain)


def _threshold(samples):
    """Compare the full terminal loss of every possible observed cutoff."""
    # The cost in the first period is fixed across these candidates.
    # No withdrawal comes first, then successively larger withdrawal sets.
    # The first minimum therefore implements the conservative tie rule.
    choices = [None, *sorted({signal for signal, _, _ in samples})]

    def loss(cut):
        return sum(n*_period(z, cut is None or signal > cut)
                   for signal, z, n in samples)

    return min(choices, key=loss)


def fit(rule, history):
    """Return (x cutoff, x+y cutoff, permit original withdrawals)."""
    _validate(history)
    initial, combined = [], []
    original = forced = 0
    for (x, y, z), n in history.items():
        if x > rule["gate"]:
            initial.append((x, z, n))
            combined.append((x+y, z, n))
            original += n*_period(z, _retains(rule, x, y))
            forced += n*_period(z, True)
    return _threshold(initial), _threshold(combined), original < forced


def assess(meta, direct, fitted, cases):
    """Return the six unnormalized losses. The direct rule is not needed."""
    _validate(cases)
    cut_x, cut_xy, allowed = fitted
    totals = dict.fromkeys(METHODS, 0)
    for (x, y, z), n in cases.items():
        totals["all"] += n*(_period(y, True) + _period(z, True))
        if x <= meta["gate"]:
            missed = n*(_period(y, False) + _period(z, False))
            for method in METHODS[:-1]:
                totals[method] += missed
            continue

        keep = _retains(meta, x, y)
        decisions = {
            "mm": keep,
            "continue": True,
            "x": cut_x is None or x > cut_x,
            "xy": cut_xy is None or x+y > cut_xy,
            "permit": not allowed or keep,
        }
        trial_loss = _period(y, True)
        for method, use in decisions.items():
            totals[method] += n*(trial_loss + _period(z, use))
    return totals
