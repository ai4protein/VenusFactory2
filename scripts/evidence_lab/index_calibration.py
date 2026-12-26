"""Compare equal-sized direct and rule-substitution calibration sets.

Each pair contributes four directions. Both the review group and the donor
chains change between calibration and assessment. Fixed rules, failed offers,
repeated offers and zero gains remain in the common assessment denominator.
"""
from __future__ import annotations

from collections import Counter
from itertools import permutations

from scripts.evidence_lab import inheritance_transfer as inherited, trial_transfer as trial


policy = inherited.policy
CHAINS = inherited.CHAINS
GENERATIONS = range(6)
FOLDS = ((1, 2, 3), (4, 5, 6))
ARMS = ("active", "frozen", "state")
LEVELS = ("direct", "meta")
METHODS = tuple(f"{a}_{level}" for a in ARMS for level in LEVELS) + (
    "active_no_withdraw", "empirical_direct", "empirical_meta", "zero", "trial_all", "keep")
N = 1404


def _group(reviews, rules, sources):
    direct = Counter()
    for review in reviews:
        for start in (0, 3, 6):
            period = review[start:start+3]
            for j in range(1, 14):
                direct.update(permutations(pool[j]-pool[0] for pool in period))
    # Both donor folds use all 15 alternatives to construct a substitution.
    _, offers = trial._opportunities(reviews, rules, sources)
    meta = []
    for chains in FOLDS:
        fold = Counter()
        for c in chains:
            fold.update(offers[c])
        meta.append(fold)
    if any(samples.total() != N for samples in (direct, *meta)):
        raise ValueError("Expected 1404 direct and 1404 substitution cases per fold")
    return direct, meta


def _support(topic, meta):
    positive = sum(n for cases in meta for (_, _, z), n in cases.items() if z > 0)
    negative = sum(n for cases in meta for (_, _, z), n in cases.items() if z < 0)
    return dict(topic=topic, positive=positive > 0, negative=negative > 0,
                both=positive > 0 and negative > 0, all_tie=positive+negative == 0,
                positive_count=positive, negative_count=negative, zero_count=2*N-positive-negative)


def _signals(total, samples, repeats=1):
    for case, n in samples.items():
        weight = n*repeats
        total["opportunities"] += weight
        for name, value in zip("xyz", case, strict=True):
            total[name+"_abs"] += weight*abs(value)
            total[name+"_nonzero"] += weight*(value != 0)


def _scale(total):
    n = total["opportunities"]
    return dict(opportunities=n, signals=3*n,
                mean_abs_bp=sum(total[k+"_abs"] for k in "xyz")/(3*n),
                nonzero_rate=sum(total[k+"_nonzero"] for k in "xyz")/(3*n),
                by_signal={k: dict(mean_abs_bp=total[k+"_abs"]/n,
                                   nonzero_rate=total[k+"_nonzero"]/n) for k in "xyz"})


def _fit(programs, calibration):
    # Single-block calibration. Deduplicate only identical retained programs.
    fit = {key: policy.propose(program, [calibration])[0] for key, program in programs.items()}
    fit[None] = policy.START
    fit["empirical"] = policy.empirical([calibration])
    return fit


def _direction(direct, meta, test, targets, losses, totals):
    """Accumulate one direction. Both calibrations are complete before scoring."""
    cache = {}

    def add(method, chain, g, rule):
        key = trial._rule(rule)
        if key not in cache:
            counts = trial._audit(rule, test)
            cache[key] = counts, sum(counts[name+"_bp"] for name in trial.ERRORS)
        counts, cost = cache[key]
        totals[method][g].update(counts)
        losses[method][chain][g][-1] += cost

    for c in CHAINS:
        chain = str(c)
        for g in GENERATIONS:
            for arm in ARMS:
                program = targets[f"{c}-{arm}", g][0]
                add(arm+"_direct", chain, g, direct[program])
                add(arm+"_meta", chain, g, meta[program])
                if arm == "active":
                    # Force continuation for every trial, preserving the fitted
                    # gate. Even the minimum legal score exceeds -10001 bp.
                    add("active_no_withdraw", chain, g, dict(meta[program], cuts=[-10001]*9))
            add("empirical_direct", chain, g, direct["empirical"])
            add("empirical_meta", chain, g, meta["empirical"])
            for method, rule in trial.FIXED.items():
                add(method, chain, g, rule)


def _details(totals):
    arms = {}
    for method, series in totals.items():
        arms[method] = []
        for g, total in enumerate(series):
            summary = trial._components(total)
            n = summary["opportunities"]
            arms[method].append(dict(generation=g, trial_rate=total["provisional"]/n,
                                     withdraw_rate=total["withdraw"]/n, **summary))
    return arms


def analyse(histories, donors, rows):
    """Return paired loss vectors, sign support and mechanisms by checkpoint.

    Loss is in percentage points. Trial and withdrawal rates use all test
    opportunities. A positive withdrawal value is the gain over continuing
    all initiated trials at the same gate. Signal summaries count the actual
    calibration uses, including two uses of each direct group across folds.
    """
    trial._validate(rows)
    pairs = len(rows)//2
    if pairs < 30:
        raise ValueError("Expected at least 30 pairs")
    programs, _, targets = inherited._compile(histories)
    donor_rules, _, sources = trial._paths(donors)
    losses = {m: {str(c): [[] for _ in GENERATIONS] for c in CHAINS} for m in METHODS}
    totals = {m: [Counter() for _ in GENERATIONS] for m in METHODS}
    signals = {level: Counter() for level in LEVELS}
    groups = []
    for i in range(0, 2*pairs, 2):
        pair = []
        for row in rows[i:i+2]:
            direct, meta = _group(row["reviews"], donor_rules, sources)
            pair.append((direct, meta))
            groups.append(_support(row["topic"], meta))
        for paths in losses.values():
            for path in paths.values():
                for vector in path:
                    vector.append(0)
        for source in (0, 1):
            calibration, offers = pair[source]
            direct_fit = _fit(programs, calibration)
            _signals(signals["direct"], calibration, repeats=2)
            for fold in (0, 1):
                meta_fit = _fit(programs, offers[fold])
                _signals(signals["meta"], offers[fold])
                test = pair[1-source][1][1-fold]
                _direction(direct_fit, meta_fit, test, targets, losses, totals)
    # Average four directions only after summing both period numerators.
    for paths in losses.values():
        for path in paths.values():
            for vector in path:
                vector[:] = [value/(4*200*N) for value in vector]
    support = dict(pairs=pairs, groups=len(groups), omitted=len(rows)%2, by_group=groups)
    for name in ("positive", "negative", "both", "all_tie"):
        support[name] = sum(row[name] for row in groups)
    details = dict(arms=_details(totals), training={k: _scale(v) for k, v in signals.items()},
                   donor_folds=[list(fold) for fold in FOLDS], opportunities_per_direction=N)
    return dict(losses=losses, support=support, details=details)
