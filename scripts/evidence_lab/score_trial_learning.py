"""Paired loss contrasts for the two-stage trial learning experiment.

The caller aligns the same held-out topics across all arms and checkpoints.
Decisions within a topic have already been averaged. Only topics and paths
contribute to the two marginal variance estimates.
"""
from __future__ import annotations

from itertools import combinations
from math import fsum, hypot, isfinite, sqrt
from statistics import variance


ARMS = ("record", "shuffled", "state", "empirical", "zero", "keep", "trial_all")
CHAINS = range(1, 7)
GENERATIONS = range(6)
# t(5) upper quantile at .05 / (2 * 8), as in score_memory.
CRITICAL = 4.5257162586536355


def _validate(primary, direct):
    expected = {(arm, c) for arm in ARMS for c in CHAINS}
    n = None
    for table in (primary, direct):
        if (not isinstance(table, dict) or set(table) != expected
                or any(type(a) is not str or type(c) is not int for a, c in table)):
            raise ValueError("Expected all seven arms with integer chains 1 through 6")
        for series in table.values():
            if not isinstance(series, (list, tuple)) or len(series) != len(GENERATIONS):
                raise ValueError("Expected six checkpoints G0 through G5")
            for row in series:
                if not isinstance(row, (list, tuple)) or len(row) < 2:
                    raise ValueError("Expected at least two topics")
                if n is None:
                    n = len(row)
                if len(row) != n:
                    raise ValueError("All checkpoints and outcomes must use the same topic count")
                if any(type(x) not in (int, float) or not 0 <= x <= 100 or not isfinite(x)
                       for x in row):
                    raise ValueError("Losses must be finite percentage points in [0,100]")
        for c in CHAINS:
            for g in (0, 1):
                shared = tuple(table["record", c][g])
                if any(tuple(table[a, c][g]) != shared for a in ("shuffled", "state")):
                    raise ValueError(f"Model arms must share G{g} losses within chain {c}")
    return n


def _mean(values):
    return fsum(values) / len(values)


def _describe(table, arm):
    by_chain = [[_mean(row) for row in table[arm, c]] for c in CHAINS]
    means = [_mean(col) for col in zip(*by_chain, strict=True)]
    return dict(trajectory=means, by_chain=by_chain,
                adjacent_gain_pp=[means[g-1]-means[g] for g in range(1, 6)],
                g0_to_g5_pp=means[0]-means[5], g1_to_g5_pp=means[1]-means[5],
                early_gain_pp=means[1]-means[3], late_gain_pp=means[3]-means[5],
                acceleration_pp=fsum((2*means[3], -means[1], -means[5])))


def _paired(table, *terms):
    """Each (coefficient, arm, generation) acts on aligned topic observations."""
    coefficients = [coef for coef, _, _ in terms]
    rows = []
    for c in CHAINS:
        sources = [table[arm, c][g] for _, arm, g in terms]
        rows.append([fsum(k*x for k, x in zip(coefficients, col, strict=True))
                     for col in zip(*sources, strict=True)])
    return rows


def _margin(values):
    # The two extreme marginal means determine the deletion range.
    deleted = []
    for extreme in (max(values), min(values)):
        retained = values.copy()
        retained.remove(extreme)
        deleted.append(_mean(retained))
    return sqrt(variance(values)/len(values)), deleted


def _estimate(gains):
    by_chain = [_mean(row) for row in gains]
    by_topic = [_mean(col) for col in zip(*gains, strict=True)]
    chain_se, leave_chain = _margin(by_chain)
    topic_se, leave_topic = _margin(by_topic)
    se = hypot(chain_se, topic_se)
    cells = [x for row in gains for x in row]
    point = _mean(cells)
    paired = dict(wins=sum(x > 0 for x in cells), losses=sum(x < 0 for x in cells),
                  ties=cells.count(0))
    return dict(pp=point, adjusted=[point-CRITICAL*se, point+CRITICAL*se], se=se,
                by_chain=by_chain, by_topic=by_topic, chain_se=chain_se, topic_se=topic_se,
                leave_chain=leave_chain, leave_topic=leave_topic, paired=paired)


def score(primary, direct):
    """Score [arm, chain][generation][topic] losses measured in percentage points.

    Primary concerns rule substitutions. Direct concerns ranking decisions.
    Lower loss is better in both. A positive effect favors recorded feedback.
    Lists of path estimates follow chains 1 through 6. Topic estimates follow
    the input order. The caller checks topic identities and shared receipts.
    """
    n = _validate(primary, direct)
    arms = {a: dict(primary=_describe(primary, a), direct=_describe(direct, a))
            for a in ARMS}
    gains = {"end_"+a: _paired(primary, (1, a, 5), (-1, "record", 5))
             for a in ("shuffled", "state", "empirical", "zero")}
    gains["end_g1"] = _paired(primary, (1, "record", 1), (-1, "record", 5))
    # Compare (late gain minus early gain) in record and each control.
    for a in ("state", "shuffled"):
        gains["accel_"+a] = _paired(primary, (2, "record", 3), (-1, "record", 1),
                                    (-1, "record", 5), (-2, a, 3), (1, a, 1), (1, a, 5))
    gains["direct_zero"] = _paired(direct, (1, "zero", 5), (-1, "record", 5))
    coincident = [[a, b] for a, b in combinations(gains, 2) if gains[a] == gains[b]]
    return dict(panel=dict(chains=len(CHAINS), topics=n, familywise_alpha=.05,
                           critical_t=CRITICAL, df=len(CHAINS)-1, comparisons=len(gains)),
                arms=arms, contrasts={k: _estimate(v) for k, v in gains.items()},
                coincident_contrasts=coincident,
                warning="Paired counts reuse chains and topics. Coincident effects do not "
                        "provide independent replications. Approximate intervals add the "
                        "two marginal variances and may count interaction variation twice.")
