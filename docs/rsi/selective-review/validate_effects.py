"""Independent validation of JSON episode summaries for selective review.

This module checks arithmetic and internal consistency from the per-run
counts. It does not authenticate delivery records or regenerate rankings.
"""

from functools import cache
from itertools import permutations
from random import Random


_ARMS = ("linked", "shuffled", "blind")
_ACTIONS = ("hold", "adopt", "revert")
_FORCED = (*_ACTIONS, "no_return")
_MENUS = ("actual", "gate")
_ERRORS = ("bad_adopt", "missed", "bad_revert", "regret")
_REFERENCES = tuple(f"column{j}" for j in range(1, 7)) + ("equal", "supervised", "incumbent")


def _check(ok, location):
    if not ok:
        raise ValueError(f"Invalid selective result at {location}")


def _same(actual, expected, path):
    if isinstance(expected, dict):
        _check(isinstance(actual, dict) and actual.keys() == expected.keys(), path + " keys")
        for k, v in expected.items():
            _same(actual[k], v, path + "/" + k)
    elif isinstance(expected, list):
        _check(isinstance(actual, list) and len(actual) == len(expected), path + " length")
        for i, v in enumerate(expected):
            _same(actual[i], v, path + "/" + str(i))
    else:
        _check(type(actual) is type(expected) and actual == expected, path)


def _number(x, maximum):
    _check(type(x) is int and 0 <= x <= maximum, "count")
    return x


def _estimators():
    rng = Random(731127)
    draws = [tuple(rng.randrange(32) for _ in range(32)) for _ in range(20000)]

    @cache
    def bounds(sums):
        if len(set(sums)) == 1:
            return sum(sums), sum(sums)
        bootstrap = sorted(sum(map(sums.__getitem__, draw)) for draw in draws)
        return bootstrap[500], bootstrap[19499]

    def estimate(grid, pools):
        # Each grid row contains the sums over eight replicates of three writers.
        line_den = 32 * 8 * pools
        den = line_den * 3
        sums = tuple(map(sum, grid))
        numerator = sum(sums)
        lo, hi = bounds(sums)
        deleted = [(numerator - x) / (31 * 24 * pools) for x in sums]
        return dict(numerator=numerator, denominator=den, mean=numerator / den,
                    lo=lo / den, hi=hi / den, episode=list(sums),
                    leave=[min(deleted), max(deleted)],
                    lines=[sum(line) / line_den for line in zip(*grid, strict=True)],
                    wins=sum(x > 0 for x in sums), losses=sum(x < 0 for x in sums))

    return estimate


def _menu(row, common, events):
    # Rebuild realized loss relative to holding and to the available best.
    chosen = row["action"]
    allowed = dict(hold=True, adopt=row["allow_a"], revert=row["allow_r"])
    _check(all(type(v) is bool for v in allowed.values()) and allowed[chosen], "action")
    _check(allowed["revert"] == (common["prior"] == "adopt"), "predecessor")
    payoff = {k: _number(row[k], 8) for k in _ACTIONS}
    h = payoff["hold"]
    _check(h == common["fixed"][-1], "incumbent")
    _check(all(allowed[k] or payoff[k] == h for k in _ACTIONS), "unavailable fallback")
    best = max(payoff.values())
    result = payoff[chosen]
    disabled = _number(row["no_return"], 8)
    _check(disabled in (h, payoff["adopt"]) and (chosen == "revert" or disabled == result),
           "no-return control")
    costs = dict(bad_adopt=0, missed=0, bad_revert=0, regret=best-result)
    if chosen == "hold":
        costs["missed"] = best-h
    else:
        costs["bad_" + chosen] = max(0, h-result)
    for key, value in dict(costs, selected=result).items():
        _same(row[key], value, "action/" + key)
    for action in _ACTIONS:
        delta = (h - best) if action == "hold" else (payoff[action] - h)
        taken = action == chosen
        flags = dict(eligible=allowed[action], n=taken, bad=taken and delta < 0,
                     good=taken and delta > 0, tie=taken and delta == 0,
                     beneficial_option=allowed[action] and delta > 0,
                     harmful_option=allowed[action] and delta < 0)
        counts = events.setdefault(action, {})
        for field, flag in flags.items():
            counts[field] = counts.get(field, 0) + int(flag)
    return dict(payoff, no_return=disabled, selected=result, **costs)


def _delay(row):
    _number(row["hits"], 8)
    _number(row["ablated_hits"], 8)
    delta = row["hits"] - row["ablated_hits"]
    _check(row["gain"] == delta and row["replayed_stages"] == 4, "delayed gain")
    _check(sum(_number(row["s2_" + a], 1) for a in _ACTIONS) == 1, "stage two")
    for outcome, key in (("adopt", "e"), ("hold", "f"), ("revert", "w")):
        active = row["s2_" + outcome]
        if outcome != "hold":
            _check(active <= _number(row["s2_can_" + outcome], 1), "stage two option")
        flag = _number(row[key + "_nonzero"], active)
        harm = _number(row[key + "_harm"], active)
        _check(row[key + "_both"] == flag * harm and row[key + "_gain"] == active * delta,
               "delayed channel")
        for tag, present in (("harm", harm), ("other", active-harm)):
            prefix = key + "_" + tag
            _check(row[prefix + "_gain"] == present * delta
                   and row[prefix + "_change"] == present * row["action_changed"],
                   "delayed partition")
    w = row["s2_revert"]
    lists = _number(row["lists_changed"], 4)
    _check(abs(delta) <= 2 * lists and row["any_list_changed"] == int(lists > 0),
           "terminal changes")
    _check(row["w_better"] == w * (delta > 0) and row["w_worse"] == w * (delta < 0),
           "delayed return sign")
    for field in ("action_changed", "lists_changed", "any_list_changed"):
        _check(row["w_" + field] == w * row[field], "return changes")
    if not any(row[k + "_nonzero"] for k in "efw"):
        _check(not any(row[k] for k in ("active_changed", "action_changed", "offer_changed",
                                        "check_pairs_changed", "lists_changed")), "zero signal")
    return {k: v for k, v in row.items()
            if k in ("gain", "hits", "ablated_hits") or k.endswith("_gain")}


def _split(cube, before, after):
    # Walk all six orders of replacing the components, one at a time.
    _check(len(cube) == 8 and cube[0] == before and cube[-1] == after, "mix endpoints")
    for count in cube:
        _number(count, 8)
    parts = ("sample", "edit", "gate")
    totals = dict.fromkeys(parts, 0)
    for order in permutations(range(3)):
        index = 0
        for j in order:
            new = index | (1 << j)
            totals[parts[j]] += cube[new] - cube[index]
            index = new
    return {"contribution." + k: v for k, v in totals.items()}


def _cells(common, path, actions, delayed):
    # Every returned entry is an integer number of hits (possibly signed).
    reference = path["linked"]
    _check(all(len(path[k]) == 5 for k in _ARMS), "checkpoints")
    start = reference[0]["yield_hits"]
    initial_support = common["support"]
    _check(start == reference[0]["both"] and reference[0]["gate"] == reference[0]["actual"],
           "common initial gate")
    _check(len(common["fixed"]) == len(_REFERENCES), "reference set")
    last = reference[-1]["yield_hits"]
    out = {}
    for name, hit in zip(_REFERENCES, common["fixed"], strict=True):
        out["fixed." + name] = _number(hit, 8)
        out["g4.over." + name] = last - hit
    for name in ("original", "uniform"):
        value = _number(path["live"][name], 8)
        out["live." + name] = value
        out["g4.over." + name] = last - value

    previous = dict(linked=start, updater=start,
                    order=start-reference[0]["unordered"])
    initial_menu = {}
    for g, linked in enumerate(reference):
        record = {}
        for arm in _ARMS:
            entry = path[arm][g]
            value = _number(entry["yield_hits"], 8)
            updater = _number(entry["updater"], 8)
            source = _number(entry["origin"], 8)
            support = _number(entry["support"], 20)
            if g == 0:
                _check(value == updater == source == start and support == initial_support,
                       "common start")
            record[arm] = value
            record[arm + "_delta"] = value - start
            record[arm + "_updater"] = updater
            record[arm + "_origin"] = source
            record[arm + "_support"] = support
            if arm != "linked":
                record["over." + arm] = record["linked"] - value
                record["updater_over." + arm] = record["linked_updater"] - updater

        y, u, o = record["linked"], record["linked_updater"], record["linked_origin"]
        s = record["linked_support"]
        order = u - _number(linked["unordered"], 8)
        if common["flips"] == 0:
            _check(order == 0, "unchanged labels")
        combined = s - initial_support
        record.update(step=y-previous["linked"], updater_step=u-previous["updater"],
                      update_delta=u-start, history_delta=o-start, interaction=(y-o)-(u-start),
                      unordered=linked["unordered"], order=order, order_step=order-previous["order"],
                      both=_number(linked["both"], 8), both_delta=linked["both"]-start,
                      support_delta=combined, combined=s+y, combined_delta=combined+y-start,
                      history_combined_delta=combined+o-start)
        if g and "mix" in path:
            record.update(_split(path["mix"][g-1], previous["linked"], y))
        previous = dict(linked=y, updater=u, order=order)
        extra = linked["delayed"]
        for key, x in _delay(extra).items():
            record["delayed_" + key] = x
        for key, x in extra.items():
            _check(type(x) is int, "delayed count")
            pair = delayed[g].setdefault(key, [0, 0])
            pair[0] += x
            pair[1] += int(x != 0)

        for label in _MENUS:
            menu = linked[label]
            pay = _menu(menu, common, actions[label][g])
            if label == "actual":
                _check(pay["selected"] == y and menu["action"] == linked["action"], "selected")
            else:
                for field in (*_ACTIONS, "allow_a", "allow_r"):
                    _check(menu[field] == reference[0]["gate"][field], "fixed offer")
            if g == 0:
                initial_menu[label] = pay
            record[label + ".opportunity"] = pay["selected"] + pay["regret"] - pay["hold"]
            record[label + ".selected"] = pay["selected"]
            record[label + ".delta"] = pay["selected"] - initial_menu[label]["selected"]
            for key in _FORCED:
                record[f"{label}.{key}"] = pay[key]
                record[f"{label}.over.{key}"] = pay["selected"] - pay[key]
            for key in _ERRORS:
                record[f"{label}.{key}"] = pay[key]
                record[f"{label}.reduction.{key}"] = initial_menu[label][key] - pay[key]
        out.update({f"g{g}.{k}": v for k, v in record.items()})
    return out


def _rules(estimates, menus, usage):
    required = {
        "sustained": [f"g{g}.step" for g in range(1, 5)]
                     + ["g4.linked_delta", "g4.both_delta"]
                     + ["g4.over." + k for k in (*_REFERENCES, "original", "uniform",
                                                 "shuffled", "blind")],
        "updating": [f"g{g}.{key}" for g in range(1, 5)
                     for key in ("updater_step", "order", "order_step")]
                    + ["g4.updater_over.shuffled", "g4.updater_over.blind"],
        "timing": ["g4.gate.delta"],
        "acquisition": ["g4.history_delta", "g4.combined_delta"],
    }
    for label in _MENUS:
        required["timing"].extend(f"g4.{label}.over.{k}" for k in _FORCED)
        required["timing"].extend(f"g4.{label}.reduction.{k}" for k in _ERRORS)
    failed = {family: [k for k in names if estimates[k]["lo"] <= 0]
              for family, names in required.items()}
    for label in _MENUS:
        last = menus[label][-1]
        failed["timing"].extend(f"{label}.unused.{k}" for k in _ACTIONS if last[k]["n"] == 0)
        if last["revert"]["good"] == 0:
            failed["timing"].append(label + ".no_beneficial_reversion")
    passed = {k: not v for k, v in failed.items()}
    passed["delivery"] = usage["all"]["valid"] == usage["all"]["requests"] == 36
    passed["joint"] = all(passed.values())
    return dict(required=required, failed=failed, passed=passed)


def _merge(logs):
    menus = {label: [] for label in _MENUS}
    for label in _MENUS:
        for g in range(5):
            counts = {}
            for action in _ACTIONS:
                records = [episode[label][g][action] for episode in logs]
                totals = {key: sum(r[key] for r in records) for key in records[0]}
                totals["episodes"] = {key: sum(r[key] > 0 for r in records) for key in records[0]}
                counts[action] = totals
            menus[label].append(counts)
    return menus


def _unit(name):
    if name.endswith(("_support", ".support_delta")):
        return 10
    if "combined" in name:
        return 14
    if ".contribution." in name:
        return 24
    return 4


def validate(episodes, results):
    """Verify the JSON scorecard. Allow supplemental estimates outside the protocol."""
    _check(len(episodes) == 32, "episode count")
    grids = {}
    logs = []
    delay = []
    sampler = [dict.fromkeys(("law", "jitter", "changed"), 0) for _ in range(3)]
    initial = {"flips": 0}
    for i, episode in enumerate(episodes):
        _check(len(episode) == 8, "replicate count")
        actions = {label: [{} for _ in range(5)] for label in _MENUS}
        delayed = [{} for _ in range(5)]
        for event in episode:
            common = event["common"]
            prior = common["prior"]
            _check(prior in ("adopt", "hold"), "initial action")
            initial[prior] = initial.get(prior, 0) + 1
            initial["flips"] += _number(common["flips"], 6)
            _check(event["paths"].keys() == {"0", "1", "2"}, "writer keys")
            for line, totals in enumerate(sampler):
                path = event["paths"][str(line)]
                _check(path["linked"][0] == event["paths"]["0"]["linked"][0],
                       "common G0 across lines")
                live = path["live"]
                for k in totals:
                    totals[k] += _number(live[k], 6)
                _check(live["law"] + live["jitter"] <= 6
                       and 0 <= live["changed"] - live["jitter"] <= live["law"],
                       "sample differences")
                record = _cells(common, path, actions, delayed)
                if not grids:
                    grids = {k: [[0] * 3 for _ in range(32)] for k in record}
                _check(record.keys() == grids.keys(), "metric names")
                for name, x in record.items():
                    grids[name][i][line] += x
        logs.append(actions)
        delay.append(delayed)
    menus = _merge(logs)
    diagnostic, involved = [], []
    for g in range(5):
        keys = delay[0][g]
        diagnostic.append({k: sum(d[g][k][0] for d in delay) for k in keys})
        involved.append({k: sum(d[g][k][1] > 0 for d in delay) for k in keys})
    estimate = _estimators()
    estimates = {k: estimate(grid, _unit(k)) for k, grid in grids.items()}
    expected = dict(menus=menus, delayed=diagnostic, delayed_involved=involved,
                    initial=initial, sampler=sampler, **_rules(estimates, menus, results["usage"]))
    for name, value in expected.items():
        _same(results.get(name), value, name)
    for name, value in estimates.items():
        _same(results["estimates"].get(name), value, name)
    return True
