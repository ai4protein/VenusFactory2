"""Second calculation from four counts, frozen JSON programs and reported effects.

Only the scoring protocol is replayed. The dispatch ledger and approval process
must separately establish which writers delivered and which policies apply.
"""
from collections import defaultdict
from fractions import Fraction as F
from operator import add, mul, sub
from random import Random


ARMS = ("aligned", "reassigned", "unaided")
MODES = ("warm", "cold", "common", "restore", "offer")
OPS = {"add": add, "sub": sub, "mul": mul, "min": min, "max": max}


def _require(ok, what):
    if not ok:
        raise ValueError(f"Independent check failed: {what}")


def _value(tree, env):
    if isinstance(tree, str):
        return env[tree]
    if type(tree) in (int, float):
        return F(str(tree))
    op, *args = tree
    a = _value(args[0], env)
    if op == "ifpos":
        return _value(args[1 if a > 0 else 2], env)
    if op == "abs":
        return abs(a)
    b = _value(args[1], env)
    if op == "div":
        val = F(0) if abs(b)*1_000_000 < 1 else a/b
    else:
        val = OPS[op](a, b)
    return max(F(-32), min(F(32), val))


def _row(raw):
    _require(len(raw) == 4 and all(type(i) is int and 0 <= i <= 3 for i in raw), "counts")
    k, h0, h1, h2 = raw
    p, q = F(1, 4), F(k+1, 5)
    # Factor the difference of two squares. Store absolute losses separately
    # in 1/1200 units so each final path is an integer in 1/2400 units.
    s, t, z = ((q-p)*(F(2*h, 3)-p-q) for h in (h0, h1, h2))
    def losses(h):
        return tuple(int(1200*(r*r+(1-2*r)*F(h, 3))) for r in (p, q))
    return s, abs(p-q)/2, t, z, losses(h1), losses(h2)


def _vote(expr, history, s, width, trial=None):
    signal = s if trial is None else (2*s+trial)/3
    n = len(history)
    scale = (abs(signal)+width+sum(abs(x) for x, _ in history))/(n+1)
    def norm(x):
        return max(F(-8), min(F(8), x/scale))
    xs = [norm(x) for x, _ in history]
    used = [a for _, a in history]
    m = n or 1
    env = dict(u=norm(signal), d=norm(width), n=F(n), rate=F(sum(used), m),
               avg=sum(xs, F())/m, mag=sum(map(abs, xs), F())/m,
               last=xs[-1] if n else F(),
               under=sum((x for x, a in zip(xs, used) if not a and x > 0), F())/m,
               over=sum((-x for x, a in zip(xs, used) if a and x < 0), F())/m)
    if trial is not None:
        env.update(prefix_delta=s, trial_delta=trial)
    return _value(expr, env) > 0


def _evaluate(rule, support, targets, common):
    # Entry and retention have different matching keys and different outcomes.
    memory = defaultdict(list)
    def decide(s, width, t):
        a = _vote(rule["entry"], memory[s > 0], s, width)
        b = _vote(rule["keep"], memory[s > 0, t > 0], s, width, t)
        return a, b
    for s, width, t, z, _, _ in support:
        a, b = (s > 0, s+t > 0) if common else decide(s, width, t)
        memory[s > 0].append(((t+b*z)/2, a))
        memory[s > 0, t > 0].append((z, b))
    # No target becomes a calibration record. Cache by pre-audit inputs only.
    seen = {}
    for s, width, t, _, first, last in targets:
        key = (s, width, t)
        if key not in seen:
            seen[key] = decide(*key)
        a, b = seen[key]
        yield first[a]+last[a and b], 2*last[b], a, a and b, b


def _milli(x, n):
    return round(1000*x/(2400*n), 8)


def _paths(test, policies, initial, profiles):
    rows = [_row(r) for r in test["rows"]]
    examples = [_row(r) for r in test["calibration"]]
    _require(len(examples) == 12 and len(initial) == 3, "support or initial size")
    supports = [examples[j:j+4] for j in (0, 4, 8)]
    by_arm = {(r["arm"], r["line"]): r["updates"] for r in policies}
    _require(len(policies) == len(by_arm) == 9 and
             all(len(v) == 3 for v in by_arm.values()), "policy grid")
    base = 9*sum(w1[0]+w2[0] for *_, w1, w2 in rows)
    paths = {}
    for arm in ARMS:
        for g in range(4):
            for mode in MODES:
                actual, forced = [0]*len(rows), [0]*len(rows)
                entries = kept = votes = 0
                for i, start in enumerate(initial):
                    rule = start
                    if g:
                        item = by_arm[arm, i][g-1]
                        rule = item["submitted" if mode == "offer" else "active"]
                    if mode == "restore":
                        rule = dict(entry=rule["entry"], keep=start["keep"])
                    for group in supports:
                        history = () if mode == "cold" else group
                        scores = _evaluate(rule, history, rows, mode == "common")
                        for j, (x, y, a, ab, b) in enumerate(scores):
                            actual[j] += x
                            forced[j] += y
                            entries += a
                            kept += ab
                            votes += b
                size = 9*len(rows)
                expected = dict(loss=_milli(sum(actual), size), gain=_milli(base-sum(actual), size),
                                forced_loss=_milli(sum(forced), size), enter=entries,
                                actual_keep=kept, rollback=entries-kept, forced_keep=votes)
                for field, value in expected.items():
                    _require(profiles[arm][g][mode][field] == value, (arm, g, mode, field))
                paths[arm, g, mode] = actual
                if mode == "warm":
                    paths[arm, g, "forced"] = forced
    return paths


def _effects(paths, j):
    # Work in absolute loss, so a positive effect is control minus treatment.
    def loss(arm, g, mode="warm"):
        return paths[arm, g, mode][j]
    def adaptation(arm, mode="warm"):
        return ((loss(arm, 3, "cold")-loss(arm, 3, mode))
                -(loss(arm, 0, "cold")-loss(arm, 0, mode)))
    a = "aligned"
    start, one, two, end = [loss(a, g) for g in range(4)]
    learn = adaptation(a)
    return dict(frozen=start-end, reassigned=loss("reassigned", 3)-end,
                unaided=loss("unaided", 3)-end, learn_frozen=learn,
                learn_reassigned=learn-adaptation("reassigned"),
                learn_unaided=learn-adaptation("unaided"),
                warm_start=loss(a, 3, "cold")-end,
                cold_change=loss(a, 0, "cold")-loss(a, 3, "cold"),
                fixed_actions=adaptation(a, "common"),
                forced=loss(a, 0, "forced")-loss(a, 3, "forced"),
                retention=loss(a, 3, "restore")-end,
                first=start-one, second=one-two, third=two-end)


def _verify_intervals(effects, roots, reported):
    names = tuple(effects[0])
    _require(set(reported) == set(names), "endpoint names")
    clusters = defaultdict(list)
    for group, row in zip(roots, effects, strict=True):
        clusters[group].append(row)
    blocks = [(len(rows), *(sum(row[k] for row in rows) for k in names))
              for rows in clusters.values()]
    for k in names:
        _require(reported[k]["effect"] == _milli(sum(r[k] for r in effects), 9*len(roots)), k)

    # Draw one joint block vector per sampled component. Divide by the number
    # of outlets in that draw, not by the size of the original panel.
    rng = Random(217419)
    draws = [[] for _ in names]
    count = len(blocks)
    for _ in range(20000):
        selected = [blocks[int(rng.random()*count)] for _ in range(count)]
        size, *sums = map(sum, zip(*selected))
        for column, total in zip(draws, sums):
            column.append(_milli(total, 9*size))
    for k, column in zip(names, draws):
        column.sort()
        bounds = [column[499], column[19499]]
        _require(bounds == reported[k]["interval"], (k, "interval"))


def check(test, policies, initial, results):
    """Check the frozen scoring outputs without reading any files."""
    roots = test["groups"]
    n = len(roots)
    _require(n > 0 and n == len(test["rows"]) == results["n"] and
             len(set(roots)) == results["components"], "scoring population")
    paths = _paths(test, policies, initial, results["profiles"])
    effects = [_effects(paths, i) for i in range(n)]
    intervals = results["intervals"]
    _verify_intervals(effects, roots, intervals)
    positive = all(intervals[k]["effect"] > 0 for k in ("first", "second", "third"))
    _require(results["increments_positive"] is positive, "increments")
    checks = ("frozen", "reassigned", "unaided")
    transfer = all(intervals[k]["interval"][0] > 0 for k in checks)
    # A failed initial dispatch also yields the never-enter program. The
    # ledger, not just the resulting rule, identifies that failure.
    if not transfer or {"entry": 0, "keep": 0} not in initial:
        _require(results["transfer"] is transfer, "transfer")
    learning = (results["transfer"] and
                all(intervals["learn_"+k]["interval"][0] > 0 for k in checks) and
                intervals["warm_start"]["effect"] > 0 and intervals["cold_change"]["effect"] >= 0)
    _require(results["learning"] is learning, "learning")
    return True
