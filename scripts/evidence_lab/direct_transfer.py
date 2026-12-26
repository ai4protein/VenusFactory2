"""Sealed calibration and numerical assessment of direct review checkpoints."""
from __future__ import annotations

from collections import Counter
from copy import deepcopy
from fractions import Fraction

from scripts.evidence_lab import direct_controls as controls, direct_pairs as pairs
from src.agent.scientist.evidence_lab import direct_review as policy


CHAINS, G, ARMS = pairs.CHAINS, range(6), policy.ARMS
METHODS = ARMS + tuple("common_"+a for a in ARMS) + controls.NAMES + ("continue",)
SUPERVISORS = ARMS + ("all", "none")
GROUP = 144
OFFERS = (len(CHAINS)-1)*len(ARMS)*4
ERRORS = ("reject_trial", "reject_final", "trial_harm", "false_accept", "false_rollback")
RANK_TESTS = {
    "g1": ("learn", 1), "g3": ("learn", 3), "reset": ("reset", 5),
    "fixed": ("fixed", 5), "state": ("state", 5), "prior4": ("prior4", 5),
    "calibrated": ("calibrated", 5), "nonstrict": ("nonstrict", 5),
    "common_g1": ("common_learn", 1), "common_reset": ("common_reset", 5),
    "strict": ("strict", 5), "empirical": ("empirical", 5), "continue": ("continue", 5),
}
JUDGE_TESTS = {
    "g0": ("learn", 0), "g1": ("learn", 1), "reset": ("reset", 5),
    "state": ("state", 5), "all": ("all", 5), "fixed": ("fixed", 5), "none": ("none", 5),
}


def _events(histories):
    expected = {f"{c}-{arm}" for c in CHAINS for arm in ARMS}
    if set(histories) != expected:
        raise ValueError("Missing or extra historical path")
    for c in CHAINS:
        for arm in ARMS:
            path = histories[f"{c}-{arm}"]
            if len(path) != 5:
                raise ValueError("Incomplete historical path")
            for g, event in enumerate(path, 1):
                parent = policy.parent(path[:g-1], arm)
                proposal, action = event["proposed"], event["action"]
                if event["before"] != parent:
                    raise ValueError("Unexpected parent checkpoint")
                if (proposal is None) != bool(event["error"]) or (action == "failed") != (proposal is None):
                    raise ValueError("Ambiguous failed offer")
                if proposal is not None and action not in (
                        ("initialize",) if g == 1 else ("accept", "reject", "rollback")):
                    raise ValueError("Invalid historical action")
                retained = proposal if action in ("initialize", "accept") else parent
                if arm == "fixed":
                    retained = dict(retained, judge=policy.OUTER)
                if event["retained"] != retained:
                    raise ValueError("Wrong retained checkpoint")
                if g == 1 and proposal != histories[f"{c}-learn"][0]["proposed"]:
                    raise ValueError("Inconsistent shared initialization")
            yield c, arm, path


def fit(histories, calibration):
    """Refit all historical slots on the same 24 reserved groups, without test input."""
    if sum(calibration.values()) != 24*GROUP:
        raise ValueError("Incomplete common calibration")
    checkpoints, offers = {}, {str(c): [] for c in CHAINS}
    fixed = controls.fit(calibration)
    cache = {}

    def refit(program, common=False):
        key = tuple(policy.START if common else program["seed"]), tuple(program["axis"])
        if key not in cache:
            cache[key] = policy.fit(program, calibration, common=common)
        return dict(deepcopy(cache[key]), judge=list(program["judge"]))

    for c, arm, path in _events(histories):
        programs = [policy.INITIAL]+[event["retained"] for event in path]
        for common in (False, True):
            name = ("common_" if common else "") + arm
            checkpoints[f"{c}-{name}"] = [refit(p, common) for p in programs]
        for g, event in enumerate(path[1:], 2):
            before, proposed = event["before"], event["proposed"]
            # Keep all logical slots. A delivery failure is a zero change.
            offers[str(c)].append(dict(path=c, arm=arm, generation=g, action=event["action"],
                                       parent=refit(before),
                                       challenger=refit(before if proposed is None else proposed)))
    return dict(controls=fixed, checkpoints=checkpoints, offers=offers)


def _support(sample):
    """Sign counts for one group or one triple, before weighting across paths."""
    out = Counter(positive=0, negative=0, tied=0, refused=0, x_zero=0,
                  sum_zero=0, y_positive=0, y_negative=0, y_zero=0)
    for (_, x, y, z), n in sample.items():
        sign = "refused" if x <= 0 else "positive" if z > 0 else "negative" if z < 0 else "tied"
        out[sign] += n
        out["x_zero"] += n*(x == 0)
        out["sum_zero"] += n*(x+y == 0)
        out["y_positive" if y > 0 else "y_negative" if y < 0 else "y_zero"] += n
    return dict(out)


def _pool(samples):
    pooled = Counter()
    for sample in samples:
        pooled.update(sample)
    return pooled


def _donors(fits, groups):
    """Produce a disjoint list of complete consecutive triples for each source.

    The inner loss has two periods. Divide the raw difference by 2*144
    before rounding once to signed integer basis points, ties to even.
    """
    if set(fits["offers"]) != set(map(str, CHAINS)):
        raise ValueError("Unexpected source paths")
    triples = len(groups)//3
    cache, sources = {}, {}

    def scores(fitted):
        key = tuple(fitted["rule"])
        if key not in cache:
            cache[key] = [policy.loss(key, group) for group in groups[:3*triples]]
        return cache[key]

    expected = {(arm, g) for arm in ARMS for g in range(2, 6)}
    for c in CHAINS:
        records = fits["offers"][str(c)]
        slots = {(r["arm"], r["generation"]) for r in records}
        if len(records) != len(expected) or slots != expected or any(r["path"] != c for r in records):
            raise ValueError("Missing, repeated or misplaced donor slot")
        sources[c] = [Counter() for _ in range(triples)]
        for record in records:
            if record["action"] == "failed" and record["parent"] != record["challenger"]:
                raise ValueError("Nonzero replacement in a failed slot")
            before, after = scores(record["parent"]), scores(record["challenger"])
            for i, sample in enumerate(sources[c]):
                gains = tuple(round(Fraction(before[j]-after[j], 2*GROUP))
                              for j in range(3*i, 3*i+3))
                sample[(0, *gains)] += 1
    union = [_pool(sources[c][i] for c in CHAINS) for i in range(triples)]
    banks = {c: [all_sources - own for all_sources, own in zip(union, sources[c], strict=True)]
             for c in CHAINS}
    if any(sample.total() != OFFERS for bank in banks.values() for sample in bank):
        raise ValueError("Wrong leave-one-path-out bank size")
    return union, banks


def _action(key, fitted, h, x, y):
    kind, spec = key
    if kind == "control":
        return controls.act(fitted, spec, h, x, y)
    if kind == "judge":
        action = policy.verdict(spec, x, y)
        return action != "reject", action == "accept"
    b, c = policy.act(spec, h, x, y)
    return b, b if kind == "continue" else c


def _key(fits, c, method, g, outer):
    if method in controls.NAMES:
        return "control", method
    name = "learn" if method == "continue" else method
    fit = fits["checkpoints"][f"{c}-{name}"][g]
    if outer:
        return "judge", tuple(fit["judge"])
    return ("continue" if method == "continue" else "rule"), tuple(fit["rule"])


def _score(sample, blocks, key, fitted):
    """Compute costs once per distinct rule, retaining the denominator of each block."""
    raw, actions, detail = {}, {}, Counter()
    for case, n in sample.items():
        h, x, y, z = case
        b, c = _action(key, fitted, h, x, y)
        actions[case] = b, c
        costs = policy.costs(x, y, z, b, c)
        raw[case] = sum(costs)
        for name, value in zip(ERRORS, costs, strict=True):
            detail[name] += n*value
            detail[name+"_count"] += n*(value > 0)
        detail["opportunities"] += n
        detail["tried"] += n*b
        detail["continued"] += n*c
        detail["withdrawn"] += n*(b-c)
        detail["refused"] += n*(not b)
        detail["avoided"] += n*(b-c)*max(-z, 0)
        detail["withdrawn_zero"] += n*(b-c)*(z == 0)
        detail["tried_x_zero"] += n*b*(x == 0)
        detail["continued_sum_zero"] += n*c*(x+y == 0)
        detail["tried_prior_conflict"] += n*b*(h*x < 0)
        detail["tried_h_negative_x_zero"] += n*b*(h < 0 and x == 0)
    vector = [sum(n*raw[k] for k, n in block.items()) for block in blocks]
    if sum(vector) != sum(detail[k] for k in ERRORS):
        raise ValueError("Cost decomposition mismatch")
    return vector, actions, detail


def _changes(counts, sample, target, baseline):
    for case, n in sample.items():
        _, x, y, z = case
        b, c = target[case]
        p, q = baseline[case]
        gain = (b-p)*y + (c-q)*z
        counts["changed"] += n*((b, c) != (p, q))
        counts["trial_changed"] += n*(b != p)
        counts["review_changed_same_trial"] += n*(b and p and c != q)
        counts["nonzero"] += n*(gain != 0)
        counts["saved"] += n*max(0, gain)
        counts["lost"] += n*max(0, -gain)
        counts["x_zero_gain"] += n*gain*(x == 0)
        counts["x_nonzero_gain"] += n*gain*(x != 0)
        counts["trial_gain"] += n*(b-p)*y
        counts["terminal_gain"] += n*(c-q)*z


def _floors(sample):
    # A clairvoyant gate may reject or pay for y and then pick the better
    # terminal option. Even foreknowledge cannot make a harmful trial free.
    future = sum(n*min(max(y, 0)+max(z, 0), max(-y, 0))
                 for (_, _, y, z), n in sample.items())
    return dict(floor=controls.lower_bound(sample),
                without_prior=controls.lower_bound(sample, with_prior=False),
                future=future)


def _evaluate(fits, banks, outer):
    methods, tests = (SUPERVISORS, JUDGE_TESTS) if outer else (METHODS, RANK_TESTS)
    size = OFFERS if outer else GROUP
    losses = {m: {} for m in methods}
    details = {m: [Counter() for _ in G] for m in methods}
    diffs = {name: Counter() for name in tests}
    bounds, cache = Counter(), {}
    for c in CHAINS:
        blocks = banks[c]
        # Ranking blocks are common across paths. Supervisor banks are not.
        if c == 1 or outer:
            cache.clear()
            sample = _pool(blocks)
            floor = _floors(sample)
        bounds.update(floor)
        actions = {}
        for method in methods:
            curve = []
            for g in G:
                key = _key(fits, c, method, g, outer)
                if key not in cache:
                    cache[key] = _score(sample, blocks, key, fits["controls"])
                raw, acts, counts = cache[key]
                if sum(raw) < floor["floor"]:
                    raise ValueError("Loss below same-information floor")
                actions[method, g] = acts
                details[method][g].update(counts)
                curve.append([v/(size*200) for v in raw])
            losses[method][str(c)] = curve
        for name, key in tests.items():
            target = "common_learn" if name.startswith("common_") else "learn"
            _changes(diffs[name], sample, actions[target, 5], actions[key])

    opportunities = len(CHAINS)*len(banks[1])*size
    def pp(total):
        return total/(200*opportunities) if opportunities else None

    upper = dict(bounds, opportunities=opportunities,
                 **{k+"_pp": pp(v) for k, v in bounds.items()})
    upper["available_pp"] = {}
    for method, curve in details.items():
        available = []
        for g, entry in enumerate(curve):
            if entry["opportunities"] != opportunities:
                raise ValueError("Incorrect exposure")
            cost = sum(entry[k] for k in ERRORS)
            available.append(pp(cost-bounds["floor"]))
            curve[g] = dict(entry, cost=cost, loss_pp={k: pp(entry[k]) for k in ERRORS})
        upper["available_pp"][method] = available
    for name, (method, g) in tests.items():
        target = "common_learn" if name.startswith("common_") else "learn"
        gain = details[method][g]["cost"] - details[target][5]["cost"]
        if gain != diffs[name]["saved"]-diffs[name]["lost"]:
            raise ValueError("Discordance accounting mismatch")
    return losses, details, {k: dict(v) for k, v in diffs.items()}, upper


def _signs(samples, prefix=""):
    return {prefix+key: sum(row[key] > 0 for row in samples) for key in ("negative", "positive")}


def assess(year, rows, plan, fits):
    """Evaluate retained checkpoints without refitting. No path sees its own offers."""
    if not rows or [row["topic"] for row in rows] != list(range(1, len(rows)+1)):
        raise ValueError("Expected consecutive, ordered external topics")
    groups = [pairs.episodes(year, row, plan) for row in rows]
    if any(group.total() != GROUP for group in groups):
        raise ValueError("Incomplete document group")
    union, banks = _donors(fits, groups)
    sign_groups = [_support(group) for group in groups]
    sign_triples = [_support(sample) for sample in union]
    support = dict(groups=len(groups), triples=len(union), remainder=len(groups)%3,
                   offers_per_triple=OFFERS, union_offers_per_triple=16*len(CHAINS),
                   per_group=sign_groups, per_triple=sign_triples, by_path={},
                   **_signs(sign_groups), **_signs(sign_triples, "supervisor_"))
    for c, bank in banks.items():
        signs = [_support(sample) for sample in bank]
        support["by_path"][str(c)] = dict(per_triple=signs, **_signs(signs, "supervisor_"))
    losses, components, discordance, upper = _evaluate(fits, {c: groups for c in CHAINS}, False)
    supervisor, costs, changes, ceiling = _evaluate(fits, banks, True)
    return dict(losses=losses, supervisor=supervisor, support=support,
                components=dict(ranking=components, supervisor=costs),
                discordance=dict(ranking=discordance, supervisor=changes),
                upper=dict(ranking=upper, supervisor=ceiling))
