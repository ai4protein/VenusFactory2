"""Check frozen secondary decisions and paired losses from in-memory inputs.

Development loss tables are trusted inputs. Held losses are rebuilt from
counts and submitted programs with the independent vote interpreter.
"""
from fractions import Fraction as F
from functools import cache
import json

from check_effects import _encoded, _estimate, _resamplers, _scale, independent


_MODES = ("learned", "raw", "rotated")
_SWITCH = ("accept", "rollback")


def _check(ok, where):
    if not ok:
        raise ValueError(f"Feedback mismatch at {where}")


def _event(action, gains):
    if action == "reject":
        return "missed" if any(x > 0 for x in gains.values()) else "hold"
    if gains[action] == 0:
        return "tie"
    return "harmful" if gains[action] < 0 else "helpful"


def _gains(losses, prior, g):
    current = losses[prior[-1]]
    gains = {"accept": current-losses[g]}
    if len(prior) > 1:
        gains["rollback"] = current-losses[prior[-2]]
    return gains


def _history(record, mode, where):
    """Rebuild all three choices, independently of the stored scores and stacks."""
    base = record["real"]
    follow = record["distorted"] if mode == "rotated" else base
    saved = record["paths"][mode]
    _check(len(saved) == 3 and len(base) == len(follow) == 12, where)
    stack = [0]
    # Start each action with a single zero residual. An unavailable return
    # contributes neither a residual nor an observation to the denominator.
    residual = {a: [0] for a in _SWITCH}

    def offsets():
        return {a: F(sum(v), len(v)) for a, v in residual.items()}

    def pair(values):
        return [str(values[a]) if a in values else None for a in _SWITCH]

    route = []
    for g, item in enumerate(saved, 1):
        lo = (g-1)*4
        _check(base[lo:lo+2] == follow[lo:lo+2], (where, g, "screen shifted"))
        prior = stack
        costs = [sum(x) for x in zip(*base[lo:lo+2], strict=True)]
        screen = _gains(costs, prior, g)
        bias = offsets()
        scores = {a: v+(0 if mode == "raw" else bias[a]) for a, v in screen.items()}
        if max(scores.values()) <= 0:
            action = "reject"
        elif scores.get("rollback", 0) >= scores["accept"]:
            action, stack = "rollback", prior[:-1]
        else:
            action, stack = "accept", prior+[g]
        # Only now may both alternatives be evaluated on the second half.
        later = [sum(x) for x in zip(*follow[lo+2:lo+4], strict=True)]
        feedback = _gains(later, prior, g)
        for a, gain in feedback.items():
            residual[a].append(gain-screen[a])
        expected = dict(prior=prior, stack=stack, action=action, scores=pair(scores),
                        screen=[screen.get(a) for a in _SWITCH], bias=pair(bias),
                        feedback=[feedback.get(a) for a in _SWITCH],
                        event=_event(action, feedback), next_bias=pair(offsets()))
        for field, value in expected.items():
            observed = item[field]
            if isinstance(value, list):
                observed = list(observed)
            _check(value == observed, (where, mode, g, field))
        route.append((prior, action, stack[-1]))
    return route


def _score(program, group):
    support, targets = group
    paths = []
    cost = F()
    for row in independent(json.loads(program), support, targets):
        cold, warm, *reduced = row["entry"]
        enter = warm if all(v == warm for v in reduced) else cold
        chosen = (2 if row["keep"][1] else 1) if enter else 0
        paths.append(chosen)
        cost += row["loss"][chosen]
    units = cost*F(12, 5)
    _check(len(paths) == 6 and units.denominator == 1, "loss units")
    return int(units), tuple(paths)


def _effects(table):
    """Form nine differences per lineage and group before any averaging."""
    def minus(a, b):
        return tuple(x-y for x, y in zip(a, b, strict=True))
    gains = {f"step{g}": minus(table["learned", g-1], table["learned", g])
             for g in (1, 2, 3)}
    for control in ("raw", "rotated"):
        for g in (2, 3):
            gains[control+str(g)] = minus(table[control, g], table["learned", g])
        gains[control+"_growth"] = minus(gains["step3"], minus(table[control, 2], table[control, 3]))
    return gains


def _arm(where, records, programs, groups, score, draws, saved):
    n = len(groups)
    _check(set(saved["actions"]) == set(_MODES) and
           all(len(x) == 3 for x in saved["actions"].values()), (where, "action grid"))
    controls = _MODES[1:]
    changes = {m: [dict(common_parent=0, different_choice_same_parent=0,
                        different_program=0, different_path=0) for _ in range(3)]
               for m in controls}
    losses = {m: [0]*4 for m in _MODES}
    lines = []
    for i, (record, offers) in enumerate(zip(records, programs, strict=True)):
        tag = (*where, i)
        _check(len(offers) == 4 and set(record["paths"]) == set(_MODES), tag)
        routes = {m: _history(record, m, tag) for m in _MODES}
        _check(len({path[0][2] for path in routes.values()}) == 1, (tag, "G1"))
        values = [[score(p, block) for block in groups] for p in offers]
        costs = [tuple(x for x, _ in rows) for rows in values]
        totals = list(map(sum, costs))
        table = {}
        for mode, route in routes.items():
            table[mode, 0] = costs[0]
            losses[mode][0] += totals[0]
            actions = []
            for g, (prior, action, active) in enumerate(route, 1):
                table[mode, g] = costs[active]
                losses[mode][g] += totals[active]
                feasible = prior[-2:]+[g]
                gain = totals[prior[-1]]-totals[active]
                regret = totals[active]-min(totals[k] for k in feasible)
                actions.append(dict(action=action, event=_event(action, _gains(totals, prior, g)),
                                    gain=_scale(gain, n, 1), regret=_scale(regret, n, 1)))
                if mode in controls:
                    parent, choice, selected = routes["learned"][g-1]
                    cell = changes[mode][g-1]
                    cell["common_parent"] += prior == parent
                    cell["different_choice_same_parent"] += prior == parent and action != choice
                    cell["different_program"] += offers[active] != offers[selected]
                    for (_, a), (_, b) in zip(values[active], values[selected], strict=True):
                        cell["different_path"] += sum(x != y for x, y in zip(a, b, strict=True))
            _check(actions == saved["actions"][mode][i], (tag, mode, "held decisions"))
        lines.append(_effects(table))

    means = {m: [_scale(x, n) for x in series] for m, series in losses.items()}
    _check(means == saved["loss"], (where, "loss"))
    _check(changes == saved["changes"], (where, "divergence"))
    _check(set(saved["effects"]) == set(lines[0]), (where, "contrasts"))
    passed = all(changes[m][2]["different_path"] > 0 for m in controls)
    for name in lines[0]:
        result = _estimate([v[name] for v in lines], draws)
        _check(result == saved["effects"][name], (where, name))
        passed = passed and result["ci"][0] > 0
    _check(saved["passed"] is passed, (where, "gate"))


def check_feedback(held, learned, tracks, outcomes):
    """Check feedback.json's inner results object. Return True or raise ValueError."""
    score = cache(_score)
    draws = {}
    try:
        _check(set(held) == set(learned) == set(outcomes) and "title" in held, "tasks")
        arms = {arm for arm, _ in tracks}
        _check("aligned" in arms and set(tracks) == {(a, i) for a in arms for i in range(3)}, "tracks")
        for task, blocks in held.items():
            groups = [(tuple(map(tuple, b["support"])), tuple(map(tuple, b["targets"])))
                      for b in blocks]
            n = len(groups)
            _check(n >= 20 and all(len(s) == 4 and len(t) == 6 for s, t in groups), task)
            if n not in draws:
                draws[n] = _resamplers(n)
            fitted = learned[task]["fitted"]
            index = {(r["arm"], r["line"]): r for r in fitted}
            _check(set(index) == set(tracks) and len(fitted) == len(tracks)
                   and set(outcomes[task]) == arms, (task, "lineages"))
            for arm in arms:
                records = [index[arm, i] for i in range(3)]
                programs = [tuple(map(_encoded, tracks[arm, i][1])) for i in range(3)]
                _arm((task, arm), records, programs, groups, score, draws[n], outcomes[task][arm])
    except (KeyError, IndexError, TypeError, AttributeError) as exc:
        raise ValueError("Invalid feedback input") from exc
    return True
