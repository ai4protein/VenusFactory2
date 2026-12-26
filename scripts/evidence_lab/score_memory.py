"""Paired inference on disjoint triples in the decision memory study.

Each contrast is formed within a chain and triple before aggregation. The
observational units are six model paths crossed with the common set of triples.
A triple can contribute to many decisions without adding independent evidence.
"""
from __future__ import annotations

from itertools import combinations
from math import fsum, hypot, isfinite, sqrt
from statistics import variance


ARMS = ("record", "replay", "permuted", "state", "empirical")
CHAINS = range(1, 7)
GENERATIONS = range(6)
# Two-sided familywise alpha=.05, eight contrasts, df=6-1.
# scipy.stats.t.isf(.05 / 16, df=5) with SciPy 1.18.1.
CRITICAL = 4.5257162586536355


def _validate(risks, quality):
    expected = {(a, c) for a in ARMS for c in CHAINS}
    size = None
    for table in (risks, quality):
        if (not isinstance(table, dict) or set(table) != expected
                or any(type(chain) is not int for _, chain in table)):
            raise ValueError("Expected all five arms with integer chains 1 to 6")
        for series in table.values():
            if not isinstance(series, (list, tuple)) or len(series) != len(GENERATIONS):
                raise ValueError("Expected G0 through G5")
            for values in series:
                if not isinstance(values, (list, tuple)) or len(values) < 10:
                    raise ValueError("Expected at least ten held-out triples")
                if size is None:
                    size = len(values)
                if len(values) != size:
                    raise ValueError("Unpaired triple counts")
                if any(type(x) not in (int, float) or not 0 <= x <= 100 or not isfinite(x)
                       for x in values):
                    raise ValueError("Expected finite percentage points in [0,100]")
    return size


def _mean(values):
    return fsum(values) / len(values)


def _matrix(table, arm, g):
    return [table[arm, c][g] for c in CHAINS]


def _difference(left, right):
    return [[x-y for x, y in zip(a, b, strict=True)] for a, b in zip(left, right, strict=True)]


def _describe(table, arm, sign):
    values = [_mean([_mean(row) for row in _matrix(table, arm, g)]) for g in GENERATIONS]
    gains = [sign*(b-a) for a, b in zip(values[:-1], values[1:], strict=True)]
    return dict(trajectory=values, adjacent_gain_pp=gains, g0_to_g5_pp=sign*(values[-1]-values[0]))


def _margin(means):
    # Removing the largest or smallest marginal mean gives the two extremes.
    n = len(means)
    deleted = []
    for value in (max(means), min(means)):
        others = list(means)
        others.remove(value)
        deleted.append(_mean(others))
    return sqrt(variance(means)/n), deleted


def _estimate(gains):
    by_chain = [_mean(row) for row in gains]
    by_triple = [_mean(col) for col in zip(*gains, strict=True)]
    chain_se, leave_chain = _margin(by_chain)
    triple_se, leave_triple = _margin(by_triple)
    se = hypot(chain_se, triple_se)
    cells = [x for row in gains for x in row]
    point = _mean(cells)
    # W/L/T describe signs of the supplied paired measurements, without rounding.
    paired = dict(wins=sum(x > 0 for x in cells), losses=sum(x < 0 for x in cells),
                  ties=cells.count(0))
    return dict(pp=point, adjusted=[point-CRITICAL*se, point+CRITICAL*se], se=se,
                by_chain=by_chain, chain_se=chain_se, triple_se=triple_se,
                leave_chain=leave_chain, leave_triple=leave_triple, paired=paired)


def score(risks, quality):
    """Summarize [arm, chain][generation][triple] in percentage points.

    Triple identity and order must be identical across both inputs and all
    generations. The caller verifies identity, disjointness and shared G1
    receipts. Only the eight contrasts receive simultaneous intervals.
    Positive effects favour recorded experience, or faster late improvement
    for acceleration. Squaring the two marginal standard errors and adding
    them can count an interaction twice. These intervals are approximate.
    """
    n = _validate(risks, quality)
    arms = {arm: dict(risk=_describe(risks, arm, -1), quality=_describe(quality, arm, 1))
            for arm in ARMS}

    r1 = _matrix(risks, "record", 1)
    r3 = _matrix(risks, "record", 3)
    r5 = _matrix(risks, "record", 5)
    q5 = _matrix(quality, "record", 5)
    gains = {"risk_"+arm: _difference(_matrix(risks, arm, 5), r5) for arm in ARMS[1:]}
    gains["risk_g1"] = _difference(r1, r5)
    # Equal-length windows after the shared first proposal: (R3-R5) - (R1-R3).
    gains["acceleration"] = [
        [fsum((2*b, -a, -c)) for a, b, c in zip(first, middle, last, strict=True)]
        for first, middle, last in zip(r1, r3, r5, strict=True)
    ]
    gains["quality_state"] = _difference(q5, _matrix(quality, "state", 5))
    gains["quality_g1"] = _difference(q5, _matrix(quality, "record", 1))

    coincident = [[a, b] for a, b in combinations(gains, 2) if gains[a] == gains[b]]
    return dict(panel=dict(chains=len(CHAINS), triples=n, familywise_alpha=.05,
                           critical_t=CRITICAL, df=len(CHAINS)-1, comparisons=len(gains)),
                arms=arms, contrasts={k: _estimate(v) for k, v in gains.items()},
                coincident_contrasts=coincident,
                warning="Controls can coincide. Identical paired effects are not independent "
                        "replications. Counts reuse paths and triples.")
