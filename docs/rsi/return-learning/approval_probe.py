"""Post hoc sensitivity of paired approvals on the original development panels.

Each deletion is a separate diagnostic at the actual pre-decision stack.
Only a verified original choice determines the next stack. No held outcomes,
program generation, selection of a new path or file access are involved.
"""
import json

from independent import independent


_ACTIONS = ("hold", "return", "adopt")
_CHOICES = (*_ACTIONS, "failed")


def _need(ok):
    if not ok:
        raise ValueError("Inconsistent approval evidence")


def _groups(block):
    rows = block["approval"]
    _need(type(rows) is list and len(rows) == 24)
    for row in rows:
        _need(type(row) is list and len(row) == 4 and
              all(type(v) is int and 0 <= v <= 3 for v in row))
    return [(rows[:6], rows[6:12]), (rows[12:18], rows[18:])]


def _rates(groups):
    result = []
    for support, targets in groups:
        s = sum(r[3] for r in support)
        t = sum(r[3] for r in targets)
        result.append(dict(support_hits=s, target_hits=t, support_rate=s/18, target_rate=t/18))
    return result


def _score(program, groups):
    """Keep both mode losses together when a single target is removed."""
    _need(type(program) is dict and set(program) == {"offer", "restore"})
    costs, predictions = [], []
    for support, targets in groups:
        recent, own = (independent(program, support, targets, mode) for mode in ("recent", "own"))
        for a, b in zip(recent, own, strict=True):
            costs.append(a["loss"] + b["loss"])
            predictions.append((a["prediction"], b["prediction"]))
    return costs, predictions


def _choose(totals):
    if "adopt" not in totals:
        return "failed"
    return min((a for a in _ACTIONS if a in totals), key=totals.get)


def _milli(loss, targets):
    return round(1000*loss/(2*43200*targets), 9)


def _line(line, wave, stack, item, groups):
    options = {"hold": stack[-1]}
    if len(stack) > 1:
        options["return"] = stack[-2]
    if item["submitted"] is not None:
        options["adopt"] = (wave, item["submitted"])

    scores = {k: _score(program, groups) for k, (_, program) in options.items()}
    costs = {k: [sum(v[:6]), sum(v[6:])] for k, (v, _) in scores.items()}
    totals = {k: sum(v) for k, v in costs.items()}
    choice = _choose(totals)
    _need(item["choice"] == choice and item["totals"] == totals)
    _need(all(type(x) is int for x in item["totals"].values()))

    # Targets share a fixed support and do not update each other's decisions.
    # An omitted target removes both mode losses from the original sum.
    without_target = dict.fromkeys(_CHOICES, 0)
    for i in range(12):
        vote = _choose({k: totals[k] - v[0][i] for k, v in scores.items()})
        without_target[vote] += 1
    without_group = [_choose({k: v[1-j] for k, v in costs.items()}) for j in range(2)]
    group_gains = {k: [_milli(a-b, 6) for a, b in zip(costs["hold"], v, strict=True)]
                   for k, v in costs.items()}
    gains = {k: _milli(totals["hold"] - v, 12) for k, v in totals.items()}
    loss = {k: _milli(v, 12) for k, v in totals.items()}
    differences = {k: sum(a != b for a, b in zip(scores["hold"][1], pred, strict=True))
                   for k, (_, pred) in scores.items()}

    if choice == "adopt":
        stack = stack + [options["adopt"]]
    elif choice == "return":
        stack = stack[:-1]
    _need(type(item["depth"]) is int and item["depth"] == len(stack))
    _need(json.dumps(stack[-1][1], sort_keys=True) == json.dumps(item["active"], sort_keys=True))
    result = dict(line=line, versions={k: v[0] for k, v in options.items()}, active=stack[-1][0],
                  choice=choice, costs=costs, totals=totals, loss=loss, group_gains=group_gains,
                  gains=gains, different_targets=differences, without_target=without_target,
                  without_group=without_group)
    return stack, result


def _summary(lines):
    """Separate a scored alternative from permission to change on a failed slot."""
    available, eligible, distinct, beneficial = (dict.fromkeys(_ACTIONS, 0) for _ in range(4))
    chosen, target, group = (dict.fromkeys(_CHOICES, 0) for _ in range(3))
    target_changes = group_changes = 0
    for record in lines:
        action = record["choice"]
        chosen[action] += 1
        for k in record["versions"]:
            available[k] += 1
            if action != "failed" or k == "hold":
                eligible[k] += 1
                distinct[k] += int(record["different_targets"][k] > 0)
                beneficial[k] += int(record["totals"][k] < record["totals"]["hold"])
        for k, n in record["without_target"].items():
            target[k] += n
        for k in record["without_group"]:
            group[k] += 1
        target_changes += int(record["without_target"][action] < 12)
        group_changes += int(any(k != action for k in record["without_group"]))
    return dict(slots=len(lines), available=available, eligible=eligible,
                different_predictions=distinct, beats_hold=beneficial, chosen=chosen,
                without_target=target, without_group=group,
                target_sensitive_slots=target_changes, group_sensitive_slots=group_changes)


def probe(development, programs):
    """Report four original waves. Version zero is the initial program.

    Costs and totals are exact sums of both modes in units of 1/43200.
    Loss and gains are mean Brier values in thousandths. A positive gain
    favors the alternative over holding. Group deletion order is zero, one.
    """
    try:
        _need(type(development) is list and len(development) == 4)
        paths = {}
        for p in programs:
            if p["arm"] != "paired":
                continue
            i = p["line"]
            _need(type(i) is int and i in range(3) and i not in paths)
            _need(type(p["updates"]) is list and len(p["updates"]) == 4)
            paths[i] = p
        _need(len(paths) == 3)
        stacks = [[(0, paths[i]["start"])] for i in range(3)]
        waves = []
        for wave, block in enumerate(development, 1):
            groups = _groups(block)
            lines = []
            for i in range(3):
                item = paths[i]["updates"][wave-1]
                stacks[i], result = _line(i, wave, stacks[i], item, groups)
                lines.append(result)
            waves.append(dict(wave=wave, groups=_rates(groups), lines=lines, summary=_summary(lines)))
        return dict(overall=_summary([line for w in waves for line in w["lines"]]), waves=waves)
    except (KeyError, IndexError, TypeError, RecursionError, OverflowError) as exc:
        raise ValueError("Malformed approval data") from exc
