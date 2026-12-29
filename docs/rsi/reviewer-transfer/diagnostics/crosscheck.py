"""After release only: python -B -E -S diagnostics/crosscheck.py PUBLIC_DIRECTORY.

The one argument is docs/rsi/reviewer-transfer. Only the preceding public
program-review methods are imported. No private projections, logs, network
requests, new benchmark modules or stored summary values are used to score.
"""
import json
import math
import random
import sys
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path


A = ("matched", "reassigned", "absent")
MODES = ("fixed", "adaptive", "free")
FIXED = ("audit", "shrunk", "ridge")
FREE = FIXED + ("keep", "install", "restore")
S = 10000
U = 6000000
CELL = 48 * U**2
UNIT = 9 * 9 * CELL
PRIMARY = (7, 1, 1)


def need(good, where):
    if not good:
        raise ValueError(where)


def match(actual, expected, where):
    if type(expected) is dict:
        need(type(actual) is dict and actual.keys() == expected.keys(), where + " fields")
        for k, v in expected.items():
            match(actual[k], v, where + "." + str(k))
    elif type(expected) in (list, tuple):
        need(type(actual) in (list, tuple) and len(actual) == len(expected), where + " length")
        for i, (x, y) in enumerate(zip(actual, expected)):
            match(x, y, where + "[" + str(i) + "]")
    elif type(expected) is float:
        need(type(actual) in (float, int) and math.isfinite(actual)
             and abs(actual - expected) <= 1.05e-8, where)
    else:
        need(type(actual) is type(expected) and actual == expected, where)


def read(path):
    need(path.is_file() and not path.is_symlink(), "ordinary public file required")
    return json.loads(path.read_bytes())


def counts(path):
    return tuple(path.count(k) for k in range(3))


@lru_cache(maxsize=30000)
def optimum(rows, quota):
    """Suffix dynamic programming. Compare exact reward, then ordered actions."""
    @lru_cache(None)
    def solve(a, b, c):
        if not a + b + c:
            return 0, ()
        index = 9 - a - b - c
        candidates = []
        for k, n in enumerate((a, b, c)):
            if n:
                value, rest = solve(a - (k == 0), b - (k == 1), c - (k == 2))
                candidates.append((value - rows[index][k], (k,) + rest))
        return min(candidates)
    cost, path = solve(*quota)
    return -cost, path


def plan(rows, quota):
    return dict(fixed=optimum(rows, PRIMARY)[1], adaptive=optimum(rows, quota)[1],
                free=tuple(row.index(max(row)) for row in rows))


def frozen(old):
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(old))
    import menu
    import controls
    need(Path(menu.__file__).resolve().parent == old and
         Path(controls.__file__).resolve().parent == old, "archived method path")
    need(menu.DEN == CELL and menu.SCALE == S, "archived units")
    panel = read(old / "development.json")
    menus = menu.menus(True)
    models = menu.policies(panel, dict.fromkeys(v for triple in menus for v in triple))
    ridge = controls.controls([j for wave in menu.read_cases() for j in wave[0]])["ridge"]
    archive = read(old / "judges.json")["lines"]
    judges = {(r["arm"], r["line"]): tuple(menu.Selector(rule) for rule in r["active"])
              for r in archive}
    need(len(judges) == len(archive) == 9 and all(len(v) == 5 for v in judges.values()),
         "historical judge set")
    return menu, controls, panel["prior"], menus, models, ridge, judges


def terminals(inputs, old):
    """Recompute all forecasts, blind evidence, and every terminal integer SSE."""
    menu, _, prior, menus, models, _, _ = old
    features, losses = [], []
    n = len(inputs["rows"])
    need(n >= 2, "sample size")
    for key in ("seen", "strict"):
        need(len(inputs[key]) == n and all(type(z) is bool for z in inputs[key]), key)
    for row, order in zip(inputs["rows"], inputs["order"], strict=True):
        match(sorted(order), list(range(9)), "permutation")
        need(len(row) == 2, "endpoints")
        for p, y in row:
            need(len(p) == len(y) == 20 and all(type(v) is int and 0 <= v <= 10**6 for v in p)
                 and all(type(v) is int and v in (0, 1) for v in y), "episode")
        masked = [(p, y[:16]) for p, y in row]
        audit, future = menu.predictions(masked, prior, models)
        audited = tuple(tuple(y[12:]) for _, y in masked)
        features.append(tuple(menu.evidence(tuple(audit[k] for k in menus[m]),
                                            tuple(future[k] for k in menus[m]), audited)
                              for m in order))
        truth = [U*z for _, y in row for _ in range(6) for z in y[16:]]
        cost = {k: sum((v-y)**2 for v, y in zip(f, truth, strict=True))
                for k, f in future.items()}
        losses.append(tuple(tuple(cost[k] for k in menus[m]) for m in order))
    return features, losses


def verify_choices(features, old, chosen):
    menu, controls, _, _, _, ridge, judges = old
    match(chosen["inputs"], menu.digest(menu.pack(features)), "feature digest")
    audit = [tuple((0, x[0], x[1]) for x in j) for j in features]
    quotas = [counts(tuple(r.index(max(r)) for r in rows)) for rows in audit]
    match(chosen["quotas"], quotas, "free G0 counts")

    # Only the old public arithmetic expression interpreter is needed.
    from agent.scientist.evidence_lab.offline_replay import _evaluate

    @lru_cache(None)
    def values(rule, x):
        if rule == ridge:
            return (0,) + tuple(round(10**6 * math.fsum(t*w for t, w in zip(
                controls.features(x, role), ridge.beta, strict=True))) for role in range(2))
        fields = {
            key: F(z, 10**6) for key, z in zip("arstwvdexy", x, strict=True)}
        return (0,) + tuple(round(10**6 * min(1, max(-1, _evaluate(e, fields))))
                            for e in (rule.install, rule.restore))

    @lru_cache(None)
    def assignments(rule):
        planned = [plan(tuple(values(rule, x) for x in j), q)
                   for j, q in zip(features, quotas, strict=True)]
        return {m: [p[m] for p in planned] for m in MODES}

    baseline = dict(audit=assignments(menu.AUDIT), shrunk=assignments(menu.SHRUNK),
                    ridge=assignments(ridge))
    paths = {arm: [[assignments(rule) for rule in judges[arm, i]] for i in range(3)] for arm in A}
    match(chosen["reference"], baseline, "fixed decisions")
    match(chosen["rules"], paths, "reviewer decisions")
    for lines in paths.values():
        need(all(line[0] == baseline["audit"] for line in lines), "shared G0")
    return quotas


def scaled(total, n):
    return total*S/(n*UNIT)


def reward_table(paths, cases):
    selected, harmed, cost, contribution, strict, opportunities = ([0]*3 for _ in range(6))
    columns = []
    keep = uniform = oracle = regret = 0
    for path in paths:
        per_journal = []
        for j, actions in zip(cases, path, strict=True):
            q = counts(actions)
            oracle -= 9 * optimum(tuple(tuple(-x for x in row) for row in j), q)[0]
            uniform += sum(q[k]*sum(row[k] for row in j) for k in range(3))
            loss = 0
            for row, k in zip(j, actions, strict=True):
                keep += 9 * row[0]
                loss += 9 * row[k]
                best = min(row)
                charge = row[0]-best if not k else max(row[k]-row[0], 0)
                selected[k] += 1
                harmed[k] += charge > 0
                cost[k] += charge
                contribution[k] += row[0]-row[k]
                regret += row[k]-best
                if row.count(best) == 1:
                    opportunities[row.index(best)] += 1
                    strict[k] += row[k] == best
            per_journal.append(loss)
        columns.append(per_journal)
    n = len(cases)*len(paths)
    total = sum(map(sum, columns))
    need(sum(selected) == n*9 and oracle <= total, "action denominator")
    def mean(x):
        return scaled(x, n)
    def per_action(nums):
        return [mean(9*x) for x in nums]
    table = dict(loss=mean(total), regret=mean(9*regret), selected=selected,
                 harmful=harmed, cost=per_action(cost), contribution=per_action(contribution),
                 n=9*n, strict=strict, opportunities=opportunities)
    detail = dict(summary=table, mix=mean(keep-uniform), allocation=mean(uniform-total),
                  gain=mean(keep-total), constrained_regret=mean(total-oracle))
    return detail, columns


def opportunity(cases, quotas):
    lows, highs, random_loss = [], [], []
    for j, q in zip(cases, quotas, strict=True):
        highs.append(9*optimum(j, q)[0])
        lows.append(-9*optimum(tuple(tuple(-z for z in row) for row in j), q)[0])
        random_loss.append(sum(sum(col)*cnt for col, cnt in zip(zip(*j), q, strict=True)))
    spread = [hi-lo for hi, lo in zip(highs, lows)]
    return dict(low=lows, high=highs, informative=sum(x > 0 for x in spread),
                material=sum(S*x >= UNIT for x in spread)), random_loss


def contrasts(raw, fixed, n, seed):
    diffs = {}
    matched = raw["matched"]
    for k in range(1, 6):
        a, b = (k-1, k) if k < 5 else (0, 4)
        name = "step_" + str(k) if k < 5 else "g0_g4"
        diffs[name] = [[x-y for x, y in zip(line[a], line[b])] for line in matched]
    for arm in A[1:]:
        diffs["vs_"+arm] = [[m[1][j]-m[4][j]-r[1][j]+r[4][j] for j in range(n)]
                            for m, r in zip(matched, raw[arm])]
    for k in ("shrunk", "ridge", "random"):
        diffs["vs_"+k] = [[x-y for x, y in zip(fixed[k], line[4])] for line in matched]
    data = {}
    vectors = {}
    positive = True
    for name, d in diffs.items():
        writers = list(map(sum, d))
        vector = list(map(sum, zip(*d)))
        vectors[name] = vector
        total = sum(vector)
        need(sum(writers) == total, "journal aggregation")
        dropped = [scaled(total-z, 3*(n-1)) for z in vector]
        data[name] = dict(mean=scaled(total, 3*n), positive=total > 0,
                          lines=[scaled(z, n) for z in writers],
                          omit=[scaled(total-z, 2*n) for z in writers],
                          omit_journal=[min(dropped), max(dropped)])
        if name in ("vs_absent", "vs_reassigned"):
            positive &= all(total > z for z in writers)
    rng = random.Random(seed)
    draws = {key: [] for key in vectors}
    for _ in range(20000):
        indices = [rng.randrange(n) for _ in range(n)]
        for key, column in vectors.items():
            draws[key].append(sum(column[j] for j in indices))
    for key, values in draws.items():
        values.sort()
        # 19999 * .05 / 20 = 49 + 399/400.
        boundary = values[49] + 399*values[50]
        data[key].update(lower=scaled(boundary, 400*3*n), lower_positive=boundary > 0)
    return dict(journals=n, resamples=20000, seed=seed, family=20,
                lower_probability=0.0025, contrasts=data), positive


def split_stages(paths, orders, cases, mode):
    values = [[], [], []]
    for line in paths:
        for j, order, x, y in zip(cases, orders, line[0][mode], line[4][mode], strict=True):
            for row, m, a, b in zip(j, order, x, y, strict=True):
                values[m % 3].append(row[a] - row[b])
    need(all(len(v) == 9*len(cases) for v in values), "stage denominator")
    sums = list(map(sum, values))
    den = len(cases)*9*CELL
    return dict(within=[s*S/den for s in sums], omit=[(sum(sums)-s)*S/(2*den) for s in sums])


def regime(mode, choices, orders, cases, quotas, seed):
    n = len(cases)
    refs = {k: choices["reference"][k][mode] for k in FIXED}
    if mode == "free":
        refs.update({k: [(i,)*9]*n for i, k in enumerate(FREE[3:])})
    fixed, static, arms, raw = {}, {}, {}, {}
    for k, path in refs.items():
        table, col = reward_table([path], cases)
        fixed[k], static[k] = table, col[0]
    rules = choices["rules"]
    for arm in A:
        arms[arm] = []
        series = []
        for g in range(5):
            table, columns = reward_table([p[g][mode] for p in rules[arm]], cases)
            arms[arm].append(table)
            series.append(columns)
        raw[arm] = list(zip(*series, strict=True))
    stages = split_stages(rules["matched"], orders, cases, mode)
    result = dict(fixed=fixed, static=static, arms=arms, losses=raw, stages=stages)
    if mode != "free":
        q = [PRIMARY]*n if mode == "fixed" else quotas
        result["opportunity"], static["random"] = opportunity(cases, q)
        for tables in arms.values():
            for table in tables:
                match(table["mix"], fixed["audit"]["mix"], "common action budget")
                match(table["summary"]["selected"], [3*sum(col) for col in zip(*q)], "quotas")
    final = sum(sum(p[4]) for p in raw["matched"])
    marginal = {k: 3*sum(v)-final for k, v in static.items()}
    marginal.update({k: sum(sum(p[4]) for p in raw[k])-final for k in A[1:]})
    result["gains"] = {k: scaled(v, 3*n) for k, v in marginal.items()}
    thresholds = {k: S*v >= 3*n*UNIT if k in ("audit", "keep") else v > 0
                  for k, v in marginal.items()}
    result["thresholds"] = thresholds
    if mode == "fixed":
        ci, stable = contrasts(raw, static, n, seed)
        tests = dict(thresholds, journals=n >= 64, material=result["opportunity"]["material"] >= 20,
                     simultaneous=all(x["lower_positive"] for x in ci["contrasts"].values()),
                     stable=stable, stage=min(stages["omit"]) > 0)
        result.update(inference=ci, tests=tests, passes=all(tests.values()))
    return result


def period(episode, chosen, old, seed):
    features, cases = terminals(episode, old)
    quotas = verify_choices(features, old, chosen)
    result = {m: regime(m, chosen, episode["order"], cases, quotas, seed) for m in MODES}
    sizes = Counter(len(set(row)) for j in cases for row in j)
    result.update(journals=len(cases), distinct=[sizes[i] for i in (1, 2, 3)], cases=cases,
                  operational=all(result["free"]["thresholds"][k] for k in FREE))
    paths = result["fixed"]["losses"]["matched"]
    changes = [sum(p[0][j]-p[4][j] for p in paths) for j in range(len(cases))]
    result["subsets"] = {}
    for name, key, flag in (("seen", "seen", True), ("unseen", "seen", False),
                            ("strict", "strict", True), ("tied", "strict", False)):
        values = [v for v, keep in zip(changes, episode[key]) if keep is flag]
        result["subsets"][name] = dict(n=len(values), better=sum(v > 0 for v in values),
                                       worse=sum(v < 0 for v in values), tied=values.count(0),
                                       gain=scaled(sum(values), 3*len(values)) if values else None)
    return result


def report(r):
    fixed = r["fixed"]
    return dict(journals=r["journals"], distinct=r["distinct"],
                n=fixed["arms"]["matched"][0]["summary"]["n"],
                material=fixed["opportunity"]["material"], tests=fixed["tests"],
                fixed={k: [round(x["summary"]["loss"], 7) for x in seq]
                       for k, seq in fixed["arms"].items()},
                main={k: [round(v["mean"], 7), round(v["lower"], 7)]
                      for k, v in fixed["inference"]["contrasts"].items()},
                gains={m: {k: round(v, 7) for k, v in r[m]["gains"].items()} for m in MODES},
                operational=r["operational"])


def run(directory):
    root = Path(directory).resolve(strict=True)
    need(root.name == "reviewer-transfer", "expected public reviewer-transfer directory")
    old = frozen(root.parent / "program-review")
    inputs = read(root / "evaluation.json")
    paths = read(root / "choices.json")["periods"]
    need(len(inputs) == len(paths) == 2, "two windows")
    rebuilt = [period(inputs[k], paths[k], old, 41137+k) for k in range(2)]
    passes = all(p["fixed"]["passes"] for p in rebuilt)
    operational = passes and all(p["operational"] for p in rebuilt)
    match(read(root / "results.json"), dict(periods=rebuilt, placement=passes, operational=operational),
          "results")
    print(json.dumps(dict(verified=True, placement=passes, operational=operational,
                          periods=[report(p) for p in rebuilt]), indent=2))


if __name__ == "__main__":
    need(len(sys.argv) == 2, "supply the public directory")
    run(sys.argv[1])
