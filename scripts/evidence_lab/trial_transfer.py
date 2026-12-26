"""Evaluate frozen trial policies on held-out groups of literature queries.

Each policy faces proposed changes from the five other paths. The comparison
is conditional on those proposals. No choice changes a later candidate.
"""
from __future__ import annotations

from collections import Counter
from fractions import Fraction
from itertools import permutations

from scripts.evidence_lab import run_memory as run, score_trial_learning as scoring


MODELS = ("record", "shuffled", "state")
HISTORY = MODELS + ("empirical",)
ZERO = dict(gate=0, carry=50, cuts=[0]*9)
FIXED = dict(zero=ZERO, keep=dict(gate=10000, carry=50, cuts=[0]*9),
             trial_all=dict(gate=-10001, carry=50, cuts=[-10001]*9))
ERRORS = ("reject_trial", "reject_final", "trial_harm", "false_accept", "false_rollback")
EVENTS = ("reject", "provisional", "continue", "withdraw", "false_reject", "withdraw_help")
ACT = run.dm.gate.act


def _rule(rule):
    """Use the policy's values as the cache key, independent of JSON field order."""
    if (not isinstance(rule, dict) or set(rule) != {"gate", "carry", "cuts"}
            or type(rule["carry"]) is not int or not 0 <= rule["carry"] <= 100
            or not isinstance(rule["cuts"], list) or len(rule["cuts"]) != 9
            or any(type(x) is not int or not -10001 <= x <= 10000
                   for x in [rule["gate"], *rule["cuts"]])):
        raise ValueError("Invalid trial rule")
    return rule["gate"], rule["carry"], tuple(rule["cuts"])


def _paths(histories):
    expected = {f"{c}-{arm}" for c in scoring.CHAINS for arm in HISTORY}
    if not isinstance(histories, dict) or set(histories) != expected:
        raise ValueError("Expected six paths with four recorded arms each")
    rules = {_rule(r): r for r in FIXED.values()}
    start = _rule(ZERO)
    paths, sources = {}, {}
    for c in scoring.CHAINS:
        first = None
        slots = {}
        for arm in HISTORY:
            entries = histories[f"{c}-{arm}"]
            if not isinstance(entries, (list, tuple)) or len(entries) != 5:
                raise ValueError("Expected five updates per history")
            path = [start]
            for g, row in enumerate(entries, 1):
                if not isinstance(row, dict) or not {"before", "after", "proposal", "error",
                                                     "slot"} <= row.keys():
                    raise ValueError("Incomplete update")
                before, after = _rule(row["before"]), _rule(row["after"])
                if before != path[-1]:
                    raise ValueError("Discontinuous trial history")
                error = row["error"]
                if error is None:
                    proposal = _rule(row["proposal"])
                    rules[proposal] = row["proposal"]
                elif isinstance(error, str) and error and row["proposal"] is None:
                    proposal = before
                else:
                    raise ValueError("Inconsistent proposal and error")
                if after not in (before, proposal):
                    raise ValueError("Retained rule is neither parent nor proposal")
                path.append(after)
                slot = None if arm == "empirical" else f"g{g}-c{c}-"+("shared" if g == 1 else arm)
                if row["slot"] != slot:
                    raise ValueError("Unexpected physical slot")
                if slot is not None:
                    if g == 1:
                        shared = proposal, after, error
                        if first is not None and shared != first:
                            raise ValueError("Inconsistent shared first request")
                        first = shared
                    slots[slot] = before, proposal
            paths[arm, c] = path
        for arm, fixed in FIXED.items():
            paths[arm, c] = [_rule(fixed)]*6
        # G1 is one physical opportunity. A repeated proposal at a later slot
        # remains a separate opportunity, even if the two rules coincide.
        sources[c] = Counter(slots[f"g{g}-c{c}-{arm}"] for g in range(1, 6)
                             for arm in (("shared",) if g == 1 else MODELS))
    return rules, paths, sources


def _validate(rows):
    def sized(value, n):
        return isinstance(value, (list, tuple)) and len(value) == n

    if not isinstance(rows, (list, tuple)) or len(rows) < 2:
        raise ValueError("Expected at least two query groups")
    for i, row in enumerate(rows, 1):
        if (not isinstance(row, dict) or type(row.get("topic")) is not int
                or row["topic"] != i or not sized(row.get("reviews"), 6)):
            raise ValueError("Expected ordered group IDs 1..n with six reviews each")
        for review in row["reviews"]:
            if not sized(review, 9):
                raise ValueError("Expected nine pools per review")
            for pool in review:
                if not sized(pool, 16) or any(type(x) is not int or not 0 <= x <= 10000
                                              for x in pool):
                    raise ValueError("Expected 16 integer basis point credits in [0,10000]")


def _period(pools, rules):
    """Sum the two-period numerators for 15 alternatives and six assignments."""
    samples = Counter()
    for j in range(1, 16):
        samples.update(permutations(pool[j]-pool[0] for pool in pools))
    # Retaining the parent always misses every positive gain. From that
    # constant subtract the signed gains in phases that used the alternative.
    keep = sum(n*(max(0, y)+max(0, z)) for (_, y, z), n in samples.items())
    terms = [(x, y, n*y, n*z) for (x, y, z), n in samples.items() if y or z]
    return {key: keep-sum(by + (cz if cz and ACT(rule, x, y) == "accept" else 0)
                          for x, y, by, cz in terms if x > key[0])
            for key, rule in rules.items()}


def _opportunities(reviews, rules, sources):
    direct = Counter()
    source = {c: Counter() for c in scoring.CHAINS}
    for review in reviews:
        periods = [_period(review[i:i+3], rules) for i in (0, 3, 6)]
        for loss in periods:
            direct.update(loss)
        for c, slots in sources.items():
            for (parent, candidate), count in slots.items():
                # First subtract full sums. The single rounding in each period
                # converts 90 two-stage losses to integer bp, ties to even.
                gains = [round(Fraction(loss[parent]-loss[candidate], 180)) for loss in periods]
                for triple in permutations(gains):
                    source[c][triple] += count
    return direct, source


def _audit(rule, opportunities):
    """Count events and cost numerators. A rejection can miss both periods."""
    total = Counter()
    for (x, y, z), n in opportunities.items():
        if x <= rule["gate"]:
            total["reject"] += n
            if y > 0 or z > 0:
                total["false_reject"] += n
            if y > 0:
                total["reject_trial"] += n
                total["reject_trial_bp"] += n*y
            if z > 0:
                total["reject_final"] += n
                total["reject_final_bp"] += n*z
            continue
        total["provisional"] += n
        if y < 0:
            total["trial_harm"] += n
            total["trial_harm_bp"] -= n*y
        if ACT(rule, x, y) == "accept":
            total["continue"] += n
            if z < 0:
                total["false_accept"] += n
                total["false_accept_bp"] -= n*z
        else:
            total["withdraw"] += n
            total["withdraw_gain_bp"] -= n*z
            if z < 0:
                total["withdraw_help"] += n
            if z > 0:
                total["false_rollback"] += n
                total["false_rollback_bp"] += n*z
    return total


def _components(total):
    n = total["reject"] + total["provisional"]
    losses = {k: total[k+"_bp"] for k in ERRORS}
    return dict(opportunities=n, counts={k: total[k] for k in EVENTS+ERRORS},
                losses_bp=losses, costs_pp={k: v/(200*n) for k, v in losses.items()},
                loss_pp=sum(losses.values())/(200*n), withdraw_pp=total["withdraw_gain_bp"]/(200*n))


def _support(table, samples):
    positive = any(z > 0 for _, _, z in samples)
    negative = any(z < 0 for _, _, z in samples)
    table["positive"] += int(positive)
    table["negative"] += int(negative)
    table["all_tie"] += int(not positive and not negative)


def analyse(histories, rows):
    """Return paired loss panels, simultaneous statistics and decision counts.

    All six reviews per topic have the same denominator. We sum integer costs
    before dividing. Direct uses 6 reviews x 3 periods x 90 opportunities.
    Primary uses 6 reviews x 5 held-out paths x 13 slots x 6 assignments.
    Loss numerators use two equally weighted periods, each in basis points.
    """
    _validate(rows)
    rules, paths, sources = _paths(histories)
    primary = {k: [[] for _ in path] for k, path in paths.items()}
    direct = {k: [[] for _ in path] for k, path in paths.items()}
    totals = {a: [Counter() for _ in scoring.GENERATIONS] for a in scoring.ARMS}
    support = dict(topics=len(rows), positive=0, negative=0, all_tie=0)
    by_chain = {str(c): dict(positive=0, negative=0, all_tie=0) for c in scoring.CHAINS}
    active = {c: {key for a in scoring.ARMS for key in paths[a, c]} for c in scoring.CHAINS}
    for row in rows:
        raw, source = _opportunities(row["reviews"], rules, sources)
        pooled = Counter()
        for samples in source.values():
            pooled.update(samples)
        _support(support, pooled)
        for c in scoring.CHAINS:
            samples = pooled - source[c]
            _support(by_chain[str(c)], samples)
            n = samples.total()
            if n != 6*5*13*6:
                raise ValueError("Incomplete cross-path panel")
            audit = {k: _audit(rules[k], samples) for k in active[c]}
            for a in scoring.ARMS:
                for g, key in enumerate(paths[a, c]):
                    result = audit[key]
                    totals[a][g].update(result)
                    numerator = sum(result[k+"_bp"] for k in ERRORS)
                    primary[a, c][g].append(numerator/(200*n))
                    direct[a, c][g].append(raw[key]/(200*6*3*90))
    support.update(by_chain=by_chain, min_positive=min(x["positive"] for x in by_chain.values()),
                   min_negative=min(x["negative"] for x in by_chain.values()))
    components = {a: [_components(t) for t in totals[a]] for a in scoring.ARMS}
    return dict(primary={f"{c}-{a}": v for (a, c), v in primary.items()},
                direct={f"{c}-{a}": v for (a, c), v in direct.items()},
                statistics=scoring.score(primary, direct), support=support, components=components)
