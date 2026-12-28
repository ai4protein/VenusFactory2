"""Whole-episode contrasts. All numerators remain integers until division."""
from collections import Counter, defaultdict
from functools import lru_cache
from operator import itemgetter
from random import Random

from rounds import ARMS, need
from trial import ACTIONS
import mixing

FIXED = tuple(f"column{i}" for i in range(1, 7)) + ("equal", "supervised", "incumbent")
MENUS = ("actual", "gate")
COSTS = ("bad_adopt", "missed", "bad_revert", "regret")
FORCE = ("hold", "adopt", "revert", "no_return")
REPLICATES, LINES, EPISODES = 8, 3, 32


def metrics(common, path):
    """Flat mapping from name to (signed hits, number of two-read pools)."""
    data = {}

    def put(name, x, n=4):
        need(name not in data and type(x) is int)
        data[name] = x, n

    family = path["linked"]
    zero = family[0]
    base = zero["yield_hits"]
    need(base == zero["origin"] == zero["updater"] == zero["both"])
    need(zero["support"] == common["support"])
    for name, hit in zip(FIXED, common["fixed"], strict=True):
        put("fixed." + name, hit)
        put("g4.over." + name, family[4]["yield_hits"] - hit)

    for g, row in enumerate(family):
        previous = family[max(0, g-1)]
        prefix = f"g{g}."
        for arm in ARMS:
            result = path[arm][g]
            value = result["yield_hits"]
            need(g or value == base)
            put(prefix + arm, value)
            put(prefix + arm + "_delta", value-base)
            put(prefix + arm + "_updater", result["updater"])
            put(prefix + arm + "_origin", result["origin"])
            put(prefix + arm + "_support", result["support"], 10)
            if arm != "linked":
                put(prefix + "over." + arm, row["yield_hits"]-value)
                put(prefix + "updater_over." + arm, row["updater"]-result["updater"])

        hits, updater, origin = row["yield_hits"], row["updater"], row["origin"]
        support = row["support"]
        put(prefix + "step", hits-previous["yield_hits"])
        put(prefix + "updater_step", updater-previous["updater"])
        put(prefix + "update_delta", updater-base)
        put(prefix + "history_delta", origin-base)
        put(prefix + "interaction", hits-updater-origin+base)
        put(prefix + "unordered", row["unordered"])
        order = updater-row["unordered"]
        put(prefix + "order", order)
        put(prefix + "order_step", order-previous["updater"]+previous["unordered"])
        put(prefix + "both", row["both"])
        put(prefix + "both_delta", row["both"]-zero["both"])
        put(prefix + "support_delta", support-zero["support"], 10)
        put(prefix + "combined", support+hits, 14)
        put(prefix + "combined_delta", support+hits-zero["support"]-base, 14)
        put(prefix + "history_combined_delta", support+origin-zero["support"]-base, 14)
        for k in ("gain", "hits", "ablated_hits", "w_gain", "e_gain", "f_gain"):
            put(prefix + "delayed_" + k, row["delayed"][k])
        for c in ("e", "f", "w"):
            for k in ("harm_gain", "other_gain"):
                put(prefix + "delayed_" + c + "_" + k, row["delayed"][c + "_" + k])
        if g:
            cube = path["mix"][g-1]
            need(cube[0] == previous["yield_hits"] and cube[7] == hits)
            for component, sixths in mixing.allocate(cube).items():
                put(prefix + "contribution." + component, sixths, 24)
        for label in MENUS:
            menu = row[label]
            selected = menu["selected"]
            need(selected == (hits if label == "actual" else menu[menu["action"]]))
            key = prefix + label + "."
            opportunity = max(menu[k] for k in ACTIONS) - menu["hold"]
            need(selected + menu["regret"] == menu["hold"] + opportunity)
            put(key + "opportunity", opportunity)
            put(key + "selected", selected)
            put(key + "delta", selected-zero[label]["selected"])
            for k in FORCE:
                put(key + k, menu[k])
                put(key + "over." + k, selected-menu[k])
            for k in COSTS:
                put(key + k, menu[k])
                put(key + "reduction." + k, zero[label][k]-menu[k])

    for k in ("original", "uniform"):
        put("live." + k, path["live"][k])
        put("g4.over." + k, family[4]["yield_hits"]-path["live"][k])
    return data


def draws():
    rng = Random(731127)
    return [itemgetter(*(rng.randrange(EPISODES) for _ in range(EPISODES)))
            for _ in range(20000)]


def intervals(totals):
    """totals[name] contains a 32 x 3 array of sums and the per-path denominator."""
    selectors = draws()

    @lru_cache(maxsize=None)
    def limits(values):
        if min(values) == max(values):
            return (sum(values),)*2
        ordered = sorted(sum(select(values)) for select in selectors)
        return ordered[500], ordered[19499]

    out = {}
    for k, (grid, unit) in totals.items():
        need(len(grid) == EPISODES and all(len(r) == LINES for r in grid))
        values = tuple(map(sum, grid))
        low, high = limits(values)
        s = sum(values)
        den = EPISODES*REPLICATES*LINES*unit
        leave = den-REPLICATES*LINES*unit
        out[k] = dict(mean=s/den, lo=low/den, hi=high/den,
                      lines=[sum(col)*LINES/den for col in zip(*grid)],
                      leave=[(s-max(values))/leave, (s-min(values))/leave],
                      episode=values, denominator=den, numerator=s,
                      wins=sum(v>0 for v in values), losses=sum(v<0 for v in values))
    return out


def actions(items):
    """Count eligible, chosen and beneficial or harmful switches and episodes."""
    totals = {}
    for action in ACTIONS:
        counts = Counter()
        episodes = defaultdict(set)
        for i, r in items:
            available = (action == "hold" or r["allow_a" if action == "adopt" else "allow_r"])
            chosen = r["action"] == action
            difference = (r[action] - r["hold"] if action != "hold" else -r["missed"])
            need(not chosen or available)
            for field, event in (
                ("eligible", available),
                ("n", chosen),
                ("bad", chosen and difference < 0),
                ("good", chosen and difference > 0),
                ("tie", chosen and difference == 0),
                ("beneficial_option", available and difference > 0),
                ("harmful_option", available and r[action] < (max(r["adopt"], r["revert"]) if action == "hold" else r["hold"])),
            ):
                counts[field] += int(event)
                if event:
                    episodes[field].add(i)
        need(counts["n"] == counts["bad"] + counts["good"] + counts["tie"])
        totals[action] = dict(counts, episodes={k:len(episodes[k]) for k in counts})
    need(sum(r["n"] for r in totals.values()) == len(items))
    return totals


def decisions(estimates, menus, usage):
    sustained = [f"g{g}.step" for g in range(1, 5)] + ["g4.linked_delta", "g4.both_delta"]
    sustained += ["g4.over."+k for k in (*FIXED, "original", "uniform", "shuffled", "blind")]
    updating = [f"g{g}.{k}" for g in range(1, 5) for k in ("updater_step", "order", "order_step")]
    updating += ["g4.updater_over." + k for k in ("shuffled", "blind")]
    timing = ["g4.gate.delta"]
    for label in MENUS:
        timing += [f"g4.{label}.over.{k}" for k in FORCE]
        timing += [f"g4.{label}.reduction.{k}" for k in COSTS]
    requirements = dict(sustained=sustained, updating=updating, timing=timing,
                        acquisition=["g4.history_delta", "g4.combined_delta"])
    failed = {key:[k for k in vals if estimates[k]["lo"] <= 0]
              for key, vals in requirements.items()}
    for label in MENUS:
        last = menus[label][4]
        for action in ACTIONS:
            if not last[action]["n"]:
                failed["timing"].append(f"{label}.unused.{action}")
        if not last["revert"]["good"]:
            failed["timing"].append(f"{label}.no_beneficial_reversion")
    passed = {key:not missing for key, missing in failed.items()}
    passed["delivery"] = usage["all"]["valid"] == usage["all"]["requests"] == 36
    passed["joint"] = all(passed.values())
    return passed, requirements, failed


def summarize(episodes, usage):
    need(len(episodes) == EPISODES)
    logs = {m:[[] for _ in range(5)] for m in MENUS}
    diagnostic = [Counter() for _ in range(5)]
    involved = [defaultdict(set) for _ in range(5)]
    sampler = [Counter() for _ in range(3)]
    blocks = {}
    initial = Counter()
    for i, episode in enumerate(episodes):
        need(len(episode) == REPLICATES)
        for event in episode:
            baseline = event["common"]
            initial[baseline["prior"]] += 1
            initial["flips"] += baseline["flips"]
            for line in range(LINES):
                path = event["paths"][str(line)]
                for key in ("law", "jitter", "changed"):
                    sampler[line][key] += path["live"][key]
                for g, row in enumerate(path["linked"]):
                    for label in MENUS:
                        logs[label][g].append((i, row[label]))
                    extra = row["delayed"]
                    diagnostic[g].update(extra)
                    for k, v in extra.items():
                        if v:
                            involved[g][k].add(i)
                record = metrics(baseline, path)
                if not blocks:
                    blocks = {k:([[0]*LINES for _ in episodes], unit)
                              for k, (_, unit) in record.items()}
                need(record.keys() == blocks.keys())
                for key, (amount, unit) in record.items():
                    grid, denominator = blocks[key]
                    need(unit == denominator)
                    grid[i][line] += amount

    estimates = intervals(blocks)
    menus = {m:[actions(log) for log in sequence] for m, sequence in logs.items()}
    passed, requirements, failed = decisions(estimates, menus, usage)
    for row in diagnostic:
        need(row["gain"] == row["e_gain"]+row["f_gain"]+row["w_gain"])
        need(row["s2_adopt"]+row["s2_hold"]+row["s2_revert"] == 768)
    return dict(usage=usage, passed=passed, required=requirements, failed=failed,
                estimates=estimates, menus=menus, delayed=diagnostic,
                delayed_involved=[{k:len(group[k]) for k in row}
                                  for row, group in zip(diagnostic, involved)],
                sampler=sampler, initial=initial)
