"""Paired loss and adaptation contrasts for the offline inheritance experiment.

The caller supplies the same ordered calibration and test pairs for every
chain, arm, checkpoint and outcome. Group pairs and chains form the two axes
of the uncertainty calculation. The individual decisions within each pair
have already been averaged.
"""
from __future__ import annotations

from itertools import combinations
from math import fsum, hypot, isfinite, pi, sin, sqrt, tan
from statistics import variance


CHAINS = range(1, 7)
GENERATIONS = range(6)
CONTROLS = ("frozen", "state", "empirical", "zero")
ARMS = ("active", *CONTROLS)
METRICS = ("primary", "direct", "adaptation", "unadapted")
ALPHA = .05
N_CONTRASTS = 12
MIN_PAIRS = 30


def _critical():
    """Invert the upper t(5) tail at alpha / (2 * 12).

    For t = sqrt(5) cot(u), the tail is the integral from zero to u of
    8 sin(v)^4 / (3 pi). Bisection avoids any external dependencies.
    """
    low, high = 0., pi/2
    for _ in range(64):
        u = (low+high)/2
        tail = (u-2*sin(2*u)/3+sin(4*u)/12)/pi
        if tail < ALPHA/(2*N_CONTRASTS):
            low = u
        else:
            high = u
    return sqrt(5)/tan((low+high)/2)


CRITICAL = _critical()


def _validate(tables):
    if not isinstance(tables, dict) or set(tables) != set(METRICS):
        raise ValueError("Expected primary, direct, adaptation and unadapted tables")
    tags = {f"{c}-{a}" for c in CHAINS for a in ARMS}
    size = None
    for metric in METRICS:
        table = tables[metric]
        if not isinstance(table, dict) or set(table) != tags:
            raise ValueError(f"{metric} requires all six chains and five arms")
        minimum = -100 if metric == "adaptation" else 0
        for tag, series in table.items():
            if not isinstance(series, (tuple, list)) or len(series) != len(GENERATIONS):
                raise ValueError(f"Expected G0 through G5 for {metric} {tag}")
            for g, row in enumerate(series):
                if not isinstance(row, (tuple, list)) or len(row) < MIN_PAIRS:
                    raise ValueError("Expected at least 30 group pairs per checkpoint")
                if size is None:
                    size = len(row)
                if len(row) != size:
                    raise ValueError("Group pair counts differ across tables")
                if any(type(v) not in (float, int) or not minimum <= v <= 100 or not isfinite(v) for v in row):
                    raise ValueError(f"Invalid percentage points for {metric} {tag} G{g}")
    return size


def _mean(values):
    return fsum(values)/len(values)


def _describe(table, arm, *, larger_is_better):
    by_chain = [[_mean(row) for row in table[f"{c}-{arm}"]] for c in CHAINS]
    levels = [_mean(col) for col in zip(*by_chain, strict=True)]
    direction = 1 if larger_is_better else -1

    def gain(start, stop):
        return direction*(levels[stop]-levels[start])

    return dict(trajectory=levels, by_chain=by_chain,
                adjacent_gain_pp=[gain(i, i+1) for i in range(5)],
                g0_to_g5_pp=gain(0, 5), g1_to_g5_pp=gain(1, 5),
                early_gain_pp=gain(1, 3), late_gain_pp=gain(3, 5),
                acceleration_pp=direction*fsum((levels[1], -2*levels[3], levels[5])))


def _paired(table, *terms):
    """Terms are signed checkpoints on an aligned chain by group-pair grid."""
    result = []
    for c in CHAINS:
        columns = [table[f"{c}-{arm}"][g] for _, arm, g in terms]
        result.append([fsum(coef*x for (coef, _, _), x in zip(terms, row, strict=True))
                       for row in zip(*columns, strict=True)])
    return result


def _margins(values):
    # For an equally weighted mean, deleting the maximum gives the smallest
    # remaining mean. Remove just one observation even when several are tied.
    deleted = []
    for extreme in (max(values), min(values)):
        omitted = values.index(extreme)
        deleted.append(_mean(values[:omitted]+values[omitted+1:]))
    return sqrt(variance(values)/len(values)), deleted


def _estimate(rows):
    by_chain = [_mean(row) for row in rows]
    by_pair = [_mean(col) for col in zip(*rows, strict=True)]
    chain_se, leave_chain = _margins(by_chain)
    pair_se, leave_pair = _margins(by_pair)
    se = hypot(chain_se, pair_se)
    values = [x for row in rows for x in row]
    point = _mean(values)
    return dict(pp=point, adjusted=[point-CRITICAL*se, point+CRITICAL*se], se=se,
                by_chain=by_chain, by_pair=by_pair, chain_se=chain_se, pair_se=pair_se,
                leave_chain=leave_chain, leave_pair=leave_pair,
                paired=dict(wins=sum(x > 0 for x in values), losses=sum(x < 0 for x in values),
                            ties=values.count(0)))


def score(tables):
    """Score four tables indexed by 'chain-arm', then G0 to G5, then pair.

    Losses are percentage points. Adaptation is seed loss minus direct loss
    and may be negative. Positive gains and contrasts always denote improvement
    or an advantage for active. Only the twelve named contrasts get intervals.
    """
    n = _validate(tables)
    arms = {a: {m: _describe(tables[m], a, larger_is_better=m == "adaptation")
                for m in METRICS} for a in ARMS}
    matrices = {}
    for metric in ("primary", "direct"):
        for control in CONTROLS:
            matrices[f"{metric}_{control}"] = _paired(tables[metric], (1, control, 5), (-1, "active", 5))
    matrices["direct_g1"] = _paired(tables["direct"], (1, "active", 1), (-1, "active", 5))
    change = ((1, "active", 5), (-1, "active", 1))
    for control in ("frozen", "state"):
        matrices["adaptation_"+control] = _paired(tables["adaptation"], *change,
                                                 (-1, control, 5), (1, control, 1))
    matrices["adaptation_g1"] = _paired(tables["adaptation"], *change)
    if len(matrices) != N_CONTRASTS:
        raise ValueError("Unexpected number of contrasts")
    coincident = [[k, v] for k, v in combinations(matrices, 2) if matrices[k] == matrices[v]]
    return dict(panel=dict(chains=len(CHAINS), pairs=n, familywise_alpha=ALPHA, critical_t=CRITICAL,
                           df=len(CHAINS)-1, comparisons=N_CONTRASTS),
                arms=arms, contrasts={k: _estimate(rows) for k, rows in matrices.items()},
                coincident_contrasts=coincident,
                warning="The same chains and group pairs recur across comparisons. Paired signs and "
                        "coincident contrasts do not provide independent replications. Approximate intervals "
                        "sum the two marginal variances and may count an interaction twice.")
