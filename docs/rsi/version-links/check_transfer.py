"""Independent exact replay of frozen decisions, credit assignment and returns.

This checks the supplied programs and offer panels, not how they were obtained.
The only project dependency is the independent revision interpreter.
"""
from collections import defaultdict
from fractions import Fraction as Q
from itertools import product

from check_revision import BRANCHES, identical, instructions, replay_group, vote

CONTROLS = ("fixed", "joint", "last", "refuse", "withdraw", "accept")
STAGES = ("empty", "all_zero", "above", "below_or_equal", "variable")
ZERO = Q()


def _check(condition, where):
    if not condition:
        raise ValueError("transfer audit: "+where)


def _conventional(policy, episode):
    """Only signs matter. Add one historical class mean per represented wave."""
    evidence = defaultdict(Q)
    decisions = []
    for wave in episode:
        batch = defaultdict(list)
        for x, y, b, c in wave:
            group = (x+y > 0,)
            subgroup = (*group, b > 0)
            if policy in ("refuse", "withdraw", "accept"):
                enter, keep = policy != "refuse", policy == "accept"
            else:
                enter = x+y + 2*evidence[group] > 0
                keep = x+y+b + 3*evidence[subgroup] > 0
            decisions.append((enter, keep))
            batch[group].append((b+c*keep)/2)
            batch[subgroup].append(c)
        if policy == "last":
            evidence.clear()
        if policy in ("joint", "last"):
            for key, values in batch.items():
                evidence[key] += sum(values)/len(values)
    return decisions


def _policy(streams, episode, rotated):
    history = defaultdict(list)
    choices = []
    attribution = dict(changed=0, across=0)
    for g, wave in enumerate(episode, 1):
        records, _ = replay_group(g, "transfer", dict(enumerate(wave)), streams, history, rotated)
        for row in records:
            choices.append((row["action"] != "R", row["forced"]))
            for key in attribution:
                attribution[key] += row[key]
    return choices, attribution


def _action(pair):
    return "R" if not pair[0] else "WA"[pair[1]]


def _reward(pair, offer):
    return (offer[2]+offer[3]*pair[1])/2 if pair[0] else ZERO


def _summary(choices, offers):
    """Regret at entry uses the better of withdrawal and continued use."""
    costs = [ZERO]*4
    returns = []
    for i, (decision, offer) in enumerate(zip(choices, offers, strict=True)):
        enter, keep = decision
        realized = _reward(decision, offer)
        returns.append(realized)
        if i < 4:
            continue
        b, c = offer[2:]
        best_admission = max(b, b+c)/2
        oracle = max(ZERO, best_admission)
        if not enter:
            costs[0] += oracle
        else:
            costs[1] += oracle-best_admission
            costs[3 if keep else 2] += best_admission-realized
    return dict(actions="".join(map(_action, choices)),
                forced="".join("1" if k else "0" for _, k in choices),
                costs=list(map(str, costs)), mean=str(sum(returns[4:])/16),
                waves=[str(sum(returns[g:g+4])/4) for g in range(0, 20, 4)])


def _changes(current, other, offers):
    delta = {"entry": [], "keep": []}
    counts = dict(forced=0, action=0, payoff=0)
    for a, b, event in list(zip(current, other, offers, strict=True))[4:]:
        value = _reward(a, event)-_reward(b, event)
        counts["forced"] += a[1] != b[1]
        counts["payoff"] += bool(value)
        if _action(a) != _action(b):
            counts["action"] += 1
            delta["keep" if a[0] and b[0] else "entry"].append(value)
    for k, values in delta.items():
        counts[k] = len(values)
        counts[k+"_nonzero"] = sum(map(bool, values))
    return dict(**counts, sums={k: str(sum(v)) for k, v in delta.items()})


def _status(prior, rows):
    if not rows:
        return "empty"
    mass = sum(abs(r[1]) for r in rows)
    if not mass:
        return "all_zero"
    if prior*len(rows) > 4*mass:
        return "above"
    if prior*len(rows) <= -4*mass:
        return "below_or_equal"
    return "variable"


def _fixed_cases(episode):
    """Support and order sensitivity hold all past choices at the fixed rule."""
    history = defaultdict(list)
    for g, wave in enumerate(episode):
        updates = defaultdict(list)
        for i, offer in enumerate(wave):
            x, y, b, c = offer
            u, v = (x+y)/2, (x+y+b)/3
            enter, keep = u > 0, v > 0
            if g:
                yield (offer, (enter, keep), (u, v), abs(x-y)/2,
                       (tuple(history[enter,]), tuple(history[enter, b > 0])))
            updates[enter,].append(((g, i), (b+c*keep)/2, enter))
            updates[enter, b > 0].append(((g, i), c, keep))
        for k, records in updates.items():
            history[k].extend(records)


def _impact(offer, base, options):
    delta = max(abs(_reward(d, offer)-_reward(base, offer)) for d in options)
    return (any(d[0] != base[0] for d in options),
            any(d[1] != base[1] for d in options),
            any(_action(d) != _action(base) for d in options), bool(delta), delta)


def _totals(rows):
    keys = ("entry", "forced", "action", "payoff")
    return dict(**{k: sum(r[i] for r in rows) for i, k in enumerate(keys)},
                mean_max_abs=str(sum(r[4] for r in rows)/len(rows)))


def _support(cases):
    result = dict(scheduled=len(cases), delivered=len(cases), missing=0, fixed_entry_keep_nonzero=0)
    for side in ("entry", "keep"):
        result[side] = dict.fromkeys((*STAGES, "variable_nonzero"), 0)
    effects = []
    for offer, base, priors, _, history in cases:
        choices = []
        sizes = (_reward((True, base[1]), offer), offer[3]/2)
        for i, side in enumerate(("entry", "keep")):
            status = _status(priors[i], history[i])
            result[side][status] += 1
            variable = status == "variable"
            nonzero = variable and bool(sizes[i])
            result[side]["variable_nonzero"] += nonzero
            if i == 1 and base[0] and nonzero:
                result["fixed_entry_keep_nonzero"] += 1
            choices.append((False, True) if variable else (base[i],))
        effects.append(_impact(offer, base, list(product(*choices))))
    result["possible"] = _totals(effects)
    return result


def _order(streams, cases):
    effects = []
    for offer, _, priors, spread, history in cases:
        choices = []
        base = []
        for stream, prior, past in zip(streams, priors, history, strict=True):
            examples = tuple(row[1:] for row in past)
            base.append(vote(stream, prior, spread, examples))
            answers = {}
            if past:
                for j, (position, _, _) in enumerate(past):
                    if position[0] == past[-1][0][0]:
                        swap = examples[:j]+examples[j+1:]+(examples[j],)
                        answers[position] = vote(stream, prior, spread, swap)
            else:
                answers[None] = base[-1]
            choices.append(answers)
        # The two histories must admit one common ordering. Contradictory
        # last positions within their intersection cannot co-occur.
        a, b = choices
        valid = [(a[i], b[j]) for i in a for j in b if i == j or i not in b or j not in a]
        effects.append(_impact(offer, base, valid))
    return _totals(effects)


def _panel(programs, episode):
    offers = [row for wave in episode for row in wave]
    cases = list(_fixed_cases(episode))
    decisions = {k: _conventional(k, episode) for k in CONTROLS}
    attribution, order, switches = {}, {}, {}
    cache, orders = {}, {}
    for key, streams in programs.items():
        for rotated, condition in enumerate(("matched", "rotated")):
            name = key+"-"+condition
            if (streams, rotated) not in cache:
                cache[streams, rotated] = _policy(streams, episode, bool(rotated))
            decisions[name], attribution[name] = cache[streams, rotated]
            _check(decisions[name][:4] == decisions["fixed"][:4], "early policy divergence")
        if any("last" in seq for seq in streams):
            if streams not in orders:
                orders[streams] = _order(streams, cases)
            order[key] = orders[streams]
    for i in range(3):
        current = decisions[f"{i}-carry-r5-matched"]
        for ref in ("fixed", "joint", f"{i}-carry-r3-matched", f"{i}-carry-r5-rotated"):
            switches[f"{i}-vs-{ref}"] = _changes(current, decisions[ref], offers)
    return dict(policies={k: _summary(v, offers) for k, v in decisions.items()},
                attribution=attribution, order=order, switches=switches,
                possible=_support(cases),
                by_wave={str(g+2): _support(cases[4*g:4*g+4]) for g in range(4)})


def _paired(cells):
    """Recompute each deletion directly rather than by subtracting column means."""
    def mean(which):
        return sum(which)/len(which) if which else None

    def report(values):
        m = mean(values)
        return str(m) if m is not None else None

    flat = [(i, j, value) for i, row in enumerate(cells) for j, value in enumerate(row)]
    value = mean([x for _, _, x in flat])
    omit = []
    result = dict(mean=str(value), positive=value > 0, cells=[list(map(str, row)) for row in cells])
    for axis, label, count in ((0, "episode", len(cells)), (1, "sequence", 3)):
        result["by_"+label] = [report([r[2] for r in flat if r[axis] == k]) for k in range(count)]
        dropped = [mean([r[2] for r in flat if r[axis] != k]) for k in range(count)]
        omit.extend(dropped)
        result["drop_"+label] = [str(x) if x is not None else None for x in dropped]
    result["survives_deletions"] = all(x is not None and x > 0 for x in omit)
    return result


def _comparisons(panels):
    scores = [{k: Q(v["mean"]) for k, v in panel["policies"].items()} for panel in panels]
    changes = {k: {} for k in BRANCHES}
    directions = {}
    for old, new in ((1, 3), (3, 5)):
        title = f"r{new}-r{old}"
        diffs = {}
        for branch in BRANCHES:
            diffs[branch] = [[row[f"{p}-{branch}-r{new}-matched"]-row[f"{p}-{branch}-r{old}-matched"]
                              for p in range(3)] for row in scores]
            changes[branch][title] = _paired(diffs[branch])
        directions["carry-"+title] = changes["carry"][title]
        for branch in ("reset", "reassign"):
            directions[f"carry-{title}-vs-{branch}"] = _paired(
                [[diffs["carry"][i][p]-diffs[branch][i][p] for p in range(3)]
                 for i in range(len(scores))])
    for control in (*CONTROLS, "rotated"):
        directions["carry-r5-vs-"+control] = _paired(
            [[row[f"{p}-carry-r5-matched"]-row[f"{p}-carry-r5-rotated" if control == "rotated" else control]
              for p in range(3)] for row in scores])
    failed = [k for k, v in directions.items() if not (v["positive"] and v["survives_deletions"])]
    return dict(episodes=len(scores), increments=changes, contrasts=directions,
                failed_directions=failed, insufficient_support=len(scores) < 3,
                encouraging=len(scores) >= 3 and not failed)


def _expected(paths, episodes):
    _check(type(episodes) is tuple and len(episodes) <= 8, "episodes")
    if not episodes:
        return dict(episodes=[], insufficient=True, encouraging=False)
    names = {f"{p}-{branch}" for p in range(3) for branch in BRANCHES}
    _check(type(paths) is dict and set(paths) == names, "policy paths")
    programs = {}
    for name in sorted(names):
        rows = paths[name]
        _check(type(rows) in (list, tuple) and len(rows) == 5, "revision count")
        for g in (1, 3, 5):
            rule = rows[g-1]["installed"]
            _check(type(rule) is dict and set(rule) == {"entry", "keep"}, "installed rule")
            programs[f"{name}-r{g}"] = tuple(instructions(rule[k]) for k in ("entry", "keep"))
    panels = []
    for episode in episodes:
        _check(type(episode) is tuple and len(episode) == 5, "episode waves")
        for wave in episode:
            _check(type(wave) is tuple and len(wave) == 4, "offers per wave")
            for offer in wave:
                _check(type(offer) is tuple and len(offer) == 4 and all(
                    type(v) is Q and max(v.numerator.bit_length(), v.denominator.bit_length()) <= 4096
                    for v in offer), "offer values")
        panels.append(_panel(programs, episode))
    comparisons = _comparisons(panels)
    return dict(episodes=panels, insufficient=False, comparisons=comparisons,
                encouraging=comparisons["encouraging"])


def verify(paths, episodes, report):
    """Verify transfer.evaluate's numerical report, without reading any files."""
    try:
        expected = _expected(paths, episodes)
        identical(report, expected, "transfer")
    except (TypeError, KeyError, IndexError, ZeroDivisionError) as exc:
        raise ValueError("Malformed transfer input") from exc
    n = len(episodes)
    return dict(episodes=n, policies=60*n, decisions=1200*n, switches=12*n,
                encouraging=expected["encouraging"])
