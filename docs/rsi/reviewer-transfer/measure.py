"""Compare frozen allocations after the action file has been committed."""
from functools import lru_cache

from bench import QUOTA, REGIMES, allocation, blinded
from controls import blind, summary
from frame import digest, need, pack
from menu import ARMS, DEN, SCALE, close
from evaluation import mask
from inference import summarize

UNIT = 81 * DEN  # 9 menus, multiplied by 9 for exact random allocation.


def loss(journal, actions):
    return 9 * sum(c.losses[a] for c, a in zip(journal, actions, strict=True))


def uniform(journal, quota):
    """Expected loss in UNIT when permuting actions within one journal."""
    return sum(sum(k * s for k, s in zip(quota, c.losses, strict=True)) for c in journal)


def bounds(cases, quotas):
    high, low, expected = [], [], []
    for row, q in zip(cases, quotas, strict=True):
        costs = tuple(c.losses for c in row)
        lo = allocation(tuple(tuple(-x for x in r) for r in costs), tuple(q))
        hi = allocation(costs, tuple(q))
        minimum, maximum, mean = loss(row, lo), loss(row, hi), uniform(row, q)
        need(0 <= minimum <= mean <= maximum <= UNIT)
        high.append(maximum)
        low.append(minimum)
        expected.append(mean)
    return dict(low=low, high=high, random=expected,
                informative=sum(b > a for a, b in zip(low, high)),
                material=sum((b-a) * SCALE >= UNIT for a, b in zip(low, high)))


def assigned(actions, cases):
    """Aggregate across writing lines on the same journals."""
    total = mix = gap = best = 0
    acted = []
    journals = []
    overall = []
    for line in actions:
        column = []
        for row, a in zip(cases, line, strict=True):
            need(len(row) == len(a) == 9 and all(type(i) is int and 0 <= i <= 2 for i in a))
            quota = tuple(a.count(k) for k in range(3))
            base = 9 * sum(c.losses[0] for c in row)
            expected = uniform(row, quota)
            value = loss(row, a)
            total += base - value
            mix += base - expected
            gap += expected - value
            costs = tuple(tuple(-v for v in c.losses) for c in row)
            best += value - loss(row, _best(costs, quota))
            journals.append(row)
            acted.append(a)
            column.append(value)
        overall.append(column)
    need(total == mix + gap and best >= 0)
    scale = SCALE / (UNIT * len(journals))
    table = summary(acted, journals)
    need(abs(table["loss"] - sum(map(sum, overall)) * scale) < 1e-7)
    return dict(summary=table, mix=mix*scale, allocation=gap*scale,
                gain=total*scale, constrained_regret=best*scale), overall


@lru_cache(maxsize=32000)
def _best(rows, quota):
    return allocation(rows, quota)


def stages(cases, orders, before, after):
    # Stage = 2 + original menu position modulo three.
    counts, gains = [0]*3, [0]*3
    for left, right in zip(before, after, strict=True):
        for j, order, a, b in zip(cases, orders, left, right, strict=True):
            for case, m, i, k in zip(j, order, a, b, strict=True):
                counts[m % 3] += 1
                gains[m % 3] += case.losses[i] - case.losses[k]
    need(counts[0] == counts[1] == counts[2] == 9*len(cases))
    return dict(within=[g*SCALE/(counts[0]*DEN) for g in gains],
                omit=[(sum(gains)-g)*SCALE/(2*counts[0]*DEN) for g in gains])


def matched_comparisons(raw, static):
    n = len(raw["matched"][0][0])
    last = sum(sum(line[4]) for line in raw["matched"])
    targets = {arm: sum(sum(line[4]) for line in raw[arm]) for arm in ARMS[1:]}
    targets.update({k: 3*sum(rows) for k, rows in static.items()})
    unit = 3*n*UNIT
    diff = {k: SCALE*(v-last) for k, v in targets.items()}
    return {k: v/unit for k, v in diff.items()}, {
        k: v >= unit if k in ("audit", "keep") else v > 0 for k, v in diff.items()}


def outcomes(mode, decisions, cases, orders, seed):
    n = len(cases)
    methods = {k: row[mode] for k, row in decisions["reference"].items()}
    if mode == "free":
        for k, name in enumerate(("keep", "install", "restore")):
            methods[name] = [(k,)*9]*n
    fixed, tables, raw, static = {}, {}, {}, {}
    for name, method in methods.items():
        fixed[name], (static[name],) = assigned([method], cases)
    paths = decisions["rules"]
    for arm in ARMS:
        tables[arm] = []
        raw[arm] = [[], [], []]
        for g in range(5):
            paths_g = [line[g][mode] for line in paths[arm]]
            table, columns = assigned(paths_g, cases)
            tables[arm].append(table)
            for dst, src in zip(raw[arm], columns, strict=True):
                dst.append(src)
    matched = paths["matched"]
    stage = stages(cases, orders, [r[0][mode] for r in matched], [r[4][mode] for r in matched])
    res = dict(fixed=fixed, arms=tables, losses=raw, static=static, stages=stage)
    if mode != "free":
        quotas = [QUOTA] * n if mode == "fixed" else decisions["quotas"]
        for choices in methods.values():
            check_counts(choices, quotas)
        for lines in paths.values():
            for line in lines:
                for active in line:
                    check_counts(active[mode], quotas)
        room = bounds(cases, quotas)
        static["random"] = room.pop("random")
        res["opportunity"] = room
        for rows in tables.values():
            for r in rows:
                need(abs(r["mix"] - fixed["audit"]["mix"]) < 1e-9)
    res["gains"], res["thresholds"] = matched_comparisons(raw, static)
    if mode == "fixed":
        ci = summarize(raw, {k: static[k] for k in ("ridge", "shrunk", "random")}, UNIT, seed)
        contrasts = ci["contrasts"]
        tests = dict(journals=n >= 64, material=room["material"] >= 20,
                     simultaneous=all(t["lower_positive"] for t in contrasts.values()),
                     stable=all(x > 0 for k in ("vs_absent", "vs_reassigned") for x in contrasts[k]["omit"]),
                     stage=all(x > 0 for x in stage["omit"]), **res["thresholds"])
        res.update(inference=ci, tests=tests, passes=all(tests.values()))
    return res


def check_counts(line, quotas):
    for row, q in zip(line, quotas, strict=True):
        need(tuple(row.count(i) for i in range(3)) == tuple(q))


def operational(thresholds):
    return all(thresholds[k] for k in ("audit", "keep", "install", "restore", "shrunk", "ridge"))


def score(panel, batch, decisions, seed):
    rows, orders = batch["rows"], batch["order"]
    x, sets, models = blinded(panel, mask([rows])[0], orders)
    need(digest(pack(x)) == decisions["inputs"])
    result = []
    for journal, order in zip(rows, orders, strict=True):
        actual, _ = close(journal, journal, panel["prior"], models, sets)
        result.append(tuple(actual[m] for m in order))
    need(blind(result) == x)
    data = {mode: outcomes(mode, decisions, result, orders, seed) for mode in REGIMES}
    data["journals"] = len(rows)
    data["distinct"] = [sum(len(set(c.losses)) == k for row in result for c in row) for k in (1, 2, 3)]
    data["operational"] = operational(data["free"]["thresholds"])
    data["cases"] = [[list(c.losses) for c in row] for row in result]
    return data
