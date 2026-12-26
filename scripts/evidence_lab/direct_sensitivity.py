"""Offline supervisor diagnostics conditional on the frozen offers and calibration.

This is a descriptive sensitivity analysis. It neither modifies the locked
comparisons nor estimates the effect of generating a different proposal bank.
"""
from __future__ import annotations

from collections import Counter
from fractions import Fraction


PATHS = tuple(str(i) for i in range(1, 7))
ARMS = ("learn", "reset", "fixed", "state")
REFERENCES = ("g0", "g1", "reset", "state", "all")
GENERATIONS = tuple(f"g{i}" for i in range(1, 6))
TRANSITIONS = tuple(zip(GENERATIONS, GENERATIONS[1:])) + (("g1", "g5"),)
ERRORS = ("false_reject", "false_accept", "false_rollback")
GROUP = 144


def _check(ok, message):
    if not ok:
        raise ValueError(message)


def _integers(vector, limits):
    return (isinstance(vector, (tuple, list)) and len(vector) == len(limits)
            and all(type(v) is int and lo <= v <= hi for v, (lo, hi) in zip(vector, limits)))


def _earnings(rule, groups):
    """Credit earned over refusal. Subtraction cancels the common opportunity cost."""
    p, gate, d, w, q, cut, e = rule
    result = []
    for group in groups:
        total = 0
        for (h, x, y, z), n in group.items():
            if 100*(x-gate)+p*h <= (100*d if h*x < 0 else 0):
                continue
            total += n*y
            if 100*(y-cut)+w*(x-y)+q*h > (100*e if h*y < 0 else 0):
                total += n*z
        result.append(total)
    return result


def _sources(fits, groups):
    """Each donor contributes 16 logical offers, including duplicate or null changes."""
    _check(len(groups) >= 3, "Need a complete triple")
    for group in groups:
        _check(isinstance(group, dict) and sum(group.values()) == GROUP
               and all(type(k) is tuple and _integers(k, [(-10000, 10000)]*4)
                       and type(n) is int and n > 0 for k, n in group.items()), "Invalid group")
    usable = groups[:len(groups)//3*3]
    cache = {}

    def earnings(item):
        rule = item["rule"]
        _check(_integers(rule, [(0, 1200), (-3000, 3000), (-3000, 3000), (0, 100),
                                (0, 1200), (-3000, 3000), (-3000, 3000)]), "Invalid ranking rule")
        key = tuple(rule)
        if key not in cache:
            cache[key] = _earnings(key, usable)
        return cache[key]

    _check(set(fits["offers"]) == set(PATHS), "Incorrect donor paths")
    sources = {}
    for path in PATHS:
        slots = {(arm, g) for arm in ARMS for g in range(2, 6)}
        bank = sources[path] = [Counter() for _ in range(len(usable)//3)]
        for offer in fits["offers"][path]:
            slot = offer["arm"], offer["generation"]
            _check(type(offer["path"]) is int and str(offer["path"]) == path
                   and type(slot[1]) is int and slot in slots, "Duplicated or misplaced donor offer")
            slots.remove(slot)
            action = offer["action"]
            _check(action in ("accept", "reject", "rollback", "failed"), "Invalid donor action")
            if action == "failed":
                _check(offer["parent"] == offer["challenger"], "Nonzero failed offer")
            old, new = earnings(offer["parent"]), earnings(offer["challenger"])
            gains = [round(Fraction(b-a, 2*GROUP)) for a, b in zip(old, new, strict=True)]
            for i, sample in enumerate(bank):
                sample[tuple(gains[3*i:3*i+3])] += 1
        _check(not slots, "Incomplete donor path")
    return sources


def _judges(fits, path):
    result = {"all": None}
    for arm in ("learn", "reset", "state"):
        series = fits["checkpoints"][f"{path}-{arm}"]
        _check(len(series) == 6, "Incomplete checkpoints")
        for i in range(6) if arm == "learn" else (5,):
            judge = series[i]["judge"]
            _check(_integers(judge, [(-100, 100), (0, 100), (-100, 100)]), "Invalid supervisor")
            result[f"g{i}" if arm == "learn" else arm] = judge
    return result


def _action(judge, a, b):
    if judge is None:
        return "accept"
    gate, w, cut = judge
    if a <= gate:
        return "reject"
    return "accept" if 100*(b-cut)+w*(a-b) > 0 else "rollback"


def _outcome(action, b, c):
    """No foreknowledge enters _action. These benchmarks see both outcomes."""
    reward = {"reject": 0, "rollback": b, "accept": b+c}[action]
    regret = max(0, b, b+c)-reward
    primary = max(b, 0)+max(c, 0)-reward
    wrong = (action == "accept" and c < 0) or (action != "accept" and c > 0)
    return ("false_"+action if wrong else None), regret, primary


def _support(bank):
    positive, negative = [], []
    for sample in bank:
        _check(sum(sample.values()) == 80, "Expected 80 offers in each target bank")
        positive.append(sum(n for (a, _, c), n in sample.items() if a > 0 and c > 0))
        negative.append(sum(n for (a, _, c), n in sample.items() if a > 0 and c < 0))
    p, m = sum(map(bool, positive)), sum(map(bool, negative))
    return dict(positive=p, negative=m, at_least_ten_each=min(p, m) >= 10,
                positive_counts=positive, negative_counts=negative)


def _diagnose(sample, judges):
    by_generation = {g: Counter({k: 0 for k in (*ERRORS, "reject", "rollback", "accept",
                     "ties", "correct", "regret", "regret_positive", "primary")}) for g in GENERATIONS}
    changes = {f"{x}_to_{y}": Counter(changed=0, corrected=0, introduced=0, error_swapped=0,
                   corrected_cost_up=0, introduced_cost_down=0, cost_up=0, cost_down=0)
               for x, y in TRANSITIONS}
    for (a, b, c), n in sample.items():
        decisions = {}
        for g, cells in by_generation.items():
            action = _action(judges[g], a, b)
            error, regret, primary = _outcome(action, b, c)
            decisions[g] = action, error, regret
            cells[action] += n
            cells[error or ("correct" if c else "ties")] += n
            cells["regret"] += n*regret
            cells["regret_positive"] += n*(regret > 0)
            cells["primary"] += n*primary
        for x, y in TRANSITIONS:
            first, old, u = decisions[x]
            second, new, v = decisions[y]
            corrected = old is not None and new is None
            introduced = old is None and new is not None
            row = changes[f"{x}_to_{y}"]
            row["changed"] += n*(first != second)
            row["corrected"] += n*corrected
            row["introduced"] += n*introduced
            row["error_swapped"] += n*(old is not None and new is not None and old != new)
            row["corrected_cost_up"] += n*(corrected and v > u)
            row["introduced_cost_down"] += n*(introduced and v < u)
            row["cost_up"] += n*(v > u)
            row["cost_down"] += n*(v < u)
    return by_generation, changes


def _summary(records, n):
    generations, transitions = {}, {}
    for i, output in enumerate((generations, transitions)):
        for key in records[0][i]:
            total = Counter()
            for item in records:
                total.update(item[i][key])
            output[key] = dict(total)
            if i == 0:
                _check(sum(total[e] for e in ERRORS)+total["ties"]+total["correct"] == n,
                       "Terminal classification count")
                output[key].update(regret_pp=total["regret"]/(200*n), primary_pp=total["primary"]/(200*n))
    return dict(opportunities=n, generations=generations, transitions=transitions)


def _losses(sample, judges):
    return {key: sum(n*_outcome(_action(judge, a, b), b, c)[2] for (a, b, c), n in sample.items())
            for key, judge in judges.items()}


def _verify(path, bank, judges, original):
    for i, sample in enumerate(bank):
        for name, total in _losses(sample, judges).items():
            arm, g = ("learn", int(name[1])) if name.startswith("g") else (name, 5)
            vector = original["supervisor"][arm][path][g]
            _check(len(vector) == len(bank) and vector[i] == total/(80*200),
                   f"Primary supervisor loss mismatch on path {path} {name} triple {i+1}")


def _compare(included, cross, triples):
    """Delete a whole path before forming the target and donor sets."""
    per_target = (len(included)-1)*16
    counts, paths = Counter(), {}
    for target in included:
        totals = Counter()
        for donor in included:
            if donor != target:
                totals.update(cross[target, donor])
        counts.update(totals)
        paths[target] = {m: (totals[m]-totals["g5"])/(200*per_target*triples) for m in REFERENCES}
    n = len(included)*per_target*triples
    return dict(targets=len(included), offers_per_triple=per_target, opportunities=n,
                mean_gain_pp={m: (counts[m]-counts["g5"])/(200*n) for m in REFERENCES},
                by_path=paths)


def analyse(fits, groups, original=None):
    """Use ordered Counters of (h,x,y,z) from direct_pairs.episodes, with h already fixed.

    Optional original is the unmodified direct_transfer.assess result for the year.
    All diagnostics use complete consecutive triples and preserve logical multiplicity.
    """
    sources = _sources(fits, groups)
    triples = len(groups)//3
    support, paths, records, cross = {}, {}, [], {}
    for target in PATHS:
        judges = _judges(fits, target)
        bank = [Counter() for _ in range(triples)]
        for donor in PATHS:
            if target == donor:
                continue
            subtotal = Counter()
            for sample, offers in zip(bank, sources[donor], strict=True):
                sample.update(offers)
                subtotal.update(offers)
            cross[target, donor] = _losses(subtotal, judges)
        support[target] = _support(bank)
        if original is not None:
            _verify(target, bank, judges, original)
        combined = Counter()
        for sample in bank:
            combined.update(sample)
        records.append(_diagnose(combined, judges))
        paths[target] = _summary(records[-1:], 80*triples)
    full = _compare(PATHS, cross, triples)
    deletion = {p: _compare([q for q in PATHS if q != p], cross, triples) for p in PATHS}
    ranges = {}
    for key in REFERENCES:
        effects = [row["mean_gain_pp"][key] for row in deletion.values()]
        ranges[key] = [min(effects), max(effects)]
    return dict(triples=triples, remainder=len(groups)%3, support=support, paths=paths,
                pooled=_summary(records, full["opportunities"]), full=full,
                joint_deletion=deletion, ranges=ranges, primary_verified=original is not None,
                scope="Descriptive supplement conditional on fixed offers and calibration. "
                      "Support counts triples separately for each target, with A positive and C "
                      "positive or negative. Ties are excluded from corrections. Changing one "
                      "error into another is a swap. Feasible action regret is max(0,B,B+C) "
                      "minus the chosen reward (0,B,B+C). Primary loss uses max(0,B)+max(0,C) "
                      "instead. Raw totals are summed basis points. Divide by twice the number "
                      "of offers and by 100 for percentage points. Positive gains favor learn G5. "
                      "Joint deletion removes a target and all its donor offers. Ranges are "
                      "sensitivity summaries. Shared offers and groups are not independent.")
