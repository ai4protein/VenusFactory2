"""Controls for two-stage review of numerical retrieval scores.

An observation is (historical credit difference, x, y, z) in integer basis
points. The gate sees only h and x. Only a trial can be continued after y.
Calibration is separate from the retrospective bound on an evaluation set.
"""
from collections import Counter
from itertools import product


NAMES = ("strict", "nonstrict", "all", "none", "prior4", "prior_only",
         "calibrated", "empirical")
_WEIGHTS = (4, 0, 1, 2, 8)


def _observations(sample):
    for key, count in sample.items():
        if (not isinstance(key, tuple) or len(key) != 4 or
                any(type(v) is not int or abs(v) > 10000 for v in key)):
            raise ValueError("expected four integer basis-point values in [-10000,10000]")
        if type(count) is not int or count < 0:
            raise ValueError("expected nonnegative integer multiplicity")
        if count:
            yield key, count


def _gains(observations, with_prior):
    # Once a trial is taken, y is paid regardless of the continuation.
    # Each subcell can add at most its positive aggregate z to the parent.
    trial, continuation = Counter(), Counter()
    for (h, x, y, z), n in observations:
        parent = (h, x) if with_prior else (x,)
        trial[parent] += n * y
        continuation[parent + (y,)] += n * z
    for key, gain in continuation.items():
        trial[key[:-1]] += max(gain, 0)
    return trial, continuation


def fit(calibration):
    """Fit the weight grid and a lookup table to calibration comparisons only.

    The first optimal weight pair wins in row-major order with px outermost.
    Observed zero aggregate gains select rejection or withdrawal. Absent
    cells are not ties and use the non-strict rule at prediction time.
    """
    observations = list(_observations(calibration))

    def gain(weights):
        px, pr = weights
        return sum(n * (y + (z if x + y + pr*h > 0 else 0))
                   for (h, x, y, z), n in observations if x + px*h > 0)

    px, pr = max(product(_WEIGHTS, repeat=2), key=gain)
    trial, continuation = _gains(observations, False)
    return {
        "px": px,
        "pr": pr,
        "trial": {str(x): value > 0 for (x,), value in sorted(trial.items())},
        "continue": {f"{x},{y}": value > 0 for (x, y), value in sorted(continuation.items())},
    }


def act(fitted, name, h, x, y):
    """Return (trial, continued use). The second action cannot undo refusal."""
    if name == "all":
        return True, True
    if name == "none":
        return False, False
    if name == "prior_only":
        return h > 0, h > 0
    if name == "strict":
        return x > 0, x > 0 and x + y > 0
    if name == "nonstrict":
        return x >= 0, x >= 0 and x + y >= 0
    if name == "empirical":
        b = fitted["trial"].get(str(x), x >= 0)
        return b, b and fitted["continue"].get(f"{x},{y}", x + y >= 0)
    if name == "prior4":
        px, pr = 4, 4
    elif name == "calibrated":
        px, pr = fitted["px"], fitted["pr"]
    else:
        raise ValueError(f"unknown direct control {name!r}")
    b = x + px*h > 0
    return b, b and x + y + pr*h > 0


def lower_bound(sample, with_prior=True):
    """Minimum unnormalised integer loss for one rule over the entire sample.

    Both decisions condition on (h,x), or just x when with_prior=False.
    Continuation can additionally depend on y. The bound uses outcomes
    retrospectively, so it must never enter the fit of a held-out policy.
    """
    observations = list(_observations(sample))
    refusal = sum(n * (max(y, 0) + max(z, 0))
                  for (_, _, y, z), n in observations)
    trial, _ = _gains(observations, with_prior)
    return refusal - sum(max(value, 0) for value in trial.values())
