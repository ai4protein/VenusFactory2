"""Independent paired effect checks from frozen choices and held count rows.

No file access. The selection of the development winners is taken as given.
All paths are scored from raw votes before forming any between-rule contrasts.
"""
from fractions import Fraction
from functools import cache
import json
from operator import itemgetter
from random import Random

from independent_guard import independent


_MODES = ("warm", "cold", "entry", "cold_entry", "majority", "both")
_SELECTORS = ("cumulative", "recent", "point", "shifted")


def _require(condition, location):
    if not condition:
        raise ValueError(f"Independent effect mismatch at {location}")


def _encoded(rule):
    if isinstance(rule, dict):
        return json.dumps(rule, sort_keys=True, separators=(",", ":")).encode()
    return rule


def _costs(rule, support, targets):
    """Sum six target costs for every guard in integer units of 1/2400."""
    def guarded(votes, tolerated):
        cold, warm, *reduced = votes
        return cold if sum(x != warm for x in reduced) > tolerated else warm

    costs = dict.fromkeys(_MODES, 0)
    for row in independent(rule, support, targets):
        e, k = row["entry"], row["keep"]
        strict = guarded(e, 0)
        choices = dict(warm=(e[1], k[1]), cold=(e[0], k[0]),
                       entry=(strict, k[1]), cold_entry=(e[0], k[1]),
                       majority=(guarded(e, 1), k[1]), both=(strict, guarded(k, 0)))
        for name, (enter, keep) in choices.items():
            costs[name] += row["loss"][int(enter)+int(enter and keep)]
    for name, amount in costs.items():
        units = amount*Fraction(12, 5)
        _require(units.denominator == 1, "loss scale")
        costs[name] = int(units)
    return costs


def _scale(amount, groups, lines=3):
    # 1000 / 2400 per target, averaged over six targets in each group.
    return round(float(Fraction(5*amount, 12*6*groups*lines)), 9)


def _resamplers(n):
    rng = Random(250631)
    indices = range(n)
    return tuple(itemgetter(*(rng.choice(indices) for _ in indices)) for _ in range(20000))


def _estimate(rows, draws):
    totals = [sum(col) for col in zip(*rows, strict=True)]
    n = len(totals)
    samples = sorted(sum(pick(totals)) for pick in draws)
    omissions = [sum(totals[:j])+sum(totals[j+1:]) for j in range(n)]
    return dict(group_totals=totals, nonzero=sum(bool(x) for x in totals),
                gain=_scale(sum(totals), n),
                line=[_scale(sum(r), n, 1) for r in rows],
                drop=[_scale(x, n-1) for x in (min(omissions), max(omissions))],
                ci=[_scale(samples[i], n) for i in (500, 19499)])


def _line(versions, policies, blocks, score):
    """Construct one trajectory per method using the locked active indices."""
    approved, offered = versions
    _require(len(approved) == len(offered) == 4 and approved[0] == offered[0], "G0")
    columns = {}
    for g in range(4):
        approved_scores = [score(approved[g], group) for group in blocks]
        for mode in _MODES:
            columns[mode, g] = tuple(v[mode] for v in approved_scores)
        columns["approved", g] = columns["entry", g]
        columns["adopt", g] = tuple(score(offered[g], b)["entry"] for b in blocks)
        for mode in _SELECTORS:
            index = policies[mode][g-1]["stack"][-1] if g else 0
            _require(type(index) is int and 0 <= index <= g, (mode, g, "version"))
            columns[mode, g] = columns["adopt", index]
    return columns


def _contrasts(c):
    """Loss of reference less loss of candidate, for one group and lineage."""
    end = c["cumulative", 3]
    safety = {m: c[m, 3]-c["entry", 3] for m in ("warm", "cold", "cold_entry", "majority")}
    learning = {m: c[m, 3]-end for m in ("shifted", "recent", "point", "adopt", "approved")}
    learning["start"] = c["cumulative", 0]-end
    trend = {f"g{g}": c["cumulative", g-1]-c["cumulative", g] for g in (1, 2, 3)}
    for m in ("recent", "shifted"):
        # Growth of the advantage equals the difference in G1-to-G3 gains.
        trend[m] = (c["cumulative", 1]-end)-(c[m, 1]-c[m, 3])
    diagnostics = dict(original_g3_vs_g0=c["warm", 0]-c["warm", 3],
                       original_g3_vs_g2=c["warm", 2]-c["warm", 3],
                       calibration=c["cold", 3]-c["warm", 3])
    return dict(safety=safety, learning=learning, trend=trend, diagnostics=diagnostics)


def check_effects(held, learned, tracks, results):
    """Check the per-task results mapping inside assess.evaluate. Return True or raise."""
    _require(set(held) == set(learned) == set(results) and "title" in held, "task keys")
    arms = {a for a, _ in tracks}
    expected = {(a, i) for a in arms for i in range(3)}
    _require("aligned" in arms and set(tracks) == expected, "lineages")
    programs = {key: tuple(tuple(map(_encoded, seq)) for seq in pair)
                for key, pair in tracks.items()}

    @cache
    def score(key, group):
        support, targets = group
        return _costs(json.loads(key), support, targets)

    draws = {}
    for task, groups in held.items():
        report = results[task]
        n = len(groups)
        _require(n == report["groups"] and n >= 20 and set(report["arms"]) == arms, task)
        if n not in draws:
            draws[n] = _resamplers(n)
        records = learned[task]["decisions"]
        histories = {(r["arm"], r["line"]): r["policies"] for r in records}
        _require(set(histories) == expected and len(records) == len(expected), (task, "decisions"))
        blocks = [(tuple(map(tuple, x["support"])), tuple(map(tuple, x["targets"])))
                  for x in groups]
        _require(all(len(s) == 4 and len(t) == 6 for s, t in blocks), (task, "group size"))
        gates = {}
        for arm, saved in report["arms"].items():
            lines = [_line(programs[arm, i], histories[arm, i], blocks, score)
                     for i in range(3)]
            for method, g in lines[0]:
                loss = _scale(sum(sum(row[method, g]) for row in lines), n)
                _require(loss == saved["loss"][method][g], (task, arm, method, g))
            effects = [[_contrasts({k: v[j] for k, v in row.items()}) for j in range(n)]
                       for row in lines]
            for topic, names in effects[0][0].items():
                _require(set(names) == set(saved[topic]), (task, arm, topic))
                passed = True
                for name in names:
                    rows = [[x[topic][name] for x in line] for line in effects]
                    actual = _estimate(rows, draws[n])
                    for field, value in actual.items():
                        _require(value == saved[topic][name][field],
                                 (task, arm, topic, name, field))
                    passed = passed and actual["ci"][0] > 0
                if arm == "aligned" and topic != "diagnostics":
                    gates[topic] = passed
        _require(gates == report["gates"], (task, "gates"))
    return True
