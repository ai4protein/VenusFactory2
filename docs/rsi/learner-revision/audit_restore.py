"""Independent paired and sequential restoration replay.

audit(report) consumes the already verified operator object in memory. Running
this module directly uses hand calculations and generated examples only.
"""

from fractions import Fraction as Q
from random import Random

import validate_operator as scalar
from validate_operator import START, ZERO, ballot, check, pair, refit, wire


POLICIES = ("never", "always", "current", "history", "reversed")
MODES = ("matched", "sequential")


def _followups():
    """Reconstruct only the ten single-group panels following the original forty."""
    reference, assignment = refit.allocate()
    data = refit.load()
    panels = []
    for model in ("adjusted", "title"):
        journals = refit.journals(data, model)
        w = refit.solve(refit.aggregate(journals, reference), Q(1, 1000), refit.ZERO)
        groups = []
        for source, targets in assignment[40:]:
            stats = refit.aggregate(journals, source)
            joint = {key: refit.solve(stats, Q(1, n), w)
                     for key, n in (("step", 100), ("light", 1000), ("strong", 10))}
            separate = [refit.solve(refit.aggregate(journals, (i,)), Q(1, 100), w)
                        for i in source]
            env = scalar.source_features(w, joint, separate)
            trio = tuple((journals[j], scalar.halves(w, journals[j])) for j in targets)
            groups.append((env, trio))
        check(len(groups) == 10, "follow-up allocation")
        panels.append(groups)
    return tuple(panels)


def _single(program, group):
    features, targets = group
    check(len(targets) == 3, "follow-up target count")
    weights = scalar.revise(program["update"], features)
    total = ZERO
    for target in targets:
        offer = scalar.signals(weights, *target)
        _, admitted, held, b, c = ballot(program, (), offer)
        if admitted:
            total += (b + held * c) / 2
    return total / 3


def _difference(child, parent):
    return (child[0] - parent[0] + child[1] - parent[1]) / 2


def _restore(policy, m, past):
    if policy == "always":
        return True
    if policy == "never":
        return False
    factor = {"current": 0, "history": 1, "reversed": -1}[policy]
    return m + factor * past < 0


def _trace(path, mode, policy, series, measure):
    """A single policy, donor path and independent pair of histories."""
    check(mode in MODES and policy in POLICIES, "replay type")
    upper = ()
    previous = {-1: ZERO, 0: ZERO, 1: ZERO}
    active = START
    rows = []
    for g, (record, candidate) in enumerate(path, 1):
        parent = record["incumbent"] if mode == "matched" else active
        if mode == "matched":
            action = record["action"]
        elif candidate is None:
            action = "F"
        else:
            offer = pair(series(candidate, g), series(parent, g))
            vote = ballot(parent, upper, offer)
            upper += (vote,)
            action = ("A" if vote[2] else "W") if vote[1] else "R"
        check(action in ("R", "W", "A", "F") and (action == "F") == (candidate is None),
              "invalid disposition")
        monitor_index = 2 * (g - 1)
        follow_index = monitor_index + 1
        distinct = candidate is not None and candidate != parent
        m = d = ZERO
        restore = False
        if distinct:
            m = _difference(measure(candidate, monitor_index), measure(parent, monitor_index))
            sign = (m > 0) - (m < 0)
            restore = _restore(policy, m, previous[sign])
        # Select before requesting the follow-up scores. No veto is applied on R/W.
        active = candidate if action == "A" and not restore else parent
        level = measure(active, follow_index)
        if distinct:
            d = _difference(measure(candidate, follow_index), measure(parent, follow_index))
            previous[sign] += d
        rows.append(dict(action=action, parent=parent, active=active, restore=restore,
                         monitor=m, audit=d, level=level))
    return rows


def audit(report):
    """Return both modes x five policies x nine paths x five scheduled decisions."""
    check(not report.get("stopped"), "incomplete writer experiment")
    slots, paths = report["slots"], report["paths"]
    expected = {f"{p}-{arm}" for p in range(3) for arm in scalar.ARMS}
    check(set(paths) == expected and len(slots) == 39, "path or slot count")
    offers = {}
    used = set()
    for name, rows in paths.items():
        p, arm = name.split("-")
        check(len(rows) == 5, "path length")
        offers[name] = []
        for g, r in enumerate(rows, 1):
            key = scalar.slot(g, int(p), arm)
            check(r["slot"] == key, "offer assignment")
            offers[name].append((r, slots[key]["program"]))
            used.add(key)
    check(set(slots) == used, "delivery coverage")
    banks, panels = scalar.inputs(), _followups()
    lower, single = {}, {}

    def series(program, generation):
        key = wire(program), generation
        if key not in lower:
            lower[key] = scalar.returns(program, generation, banks)
        return lower[key]

    def measure(program, index):
        key = wire(program), index
        if key not in single:
            single[key] = tuple(_single(program, groups[index]) for groups in panels)
        return single[key]

    return {mode: {policy: {name: _trace(path, mode, policy, series, measure)
                            for name, path in offers.items()} for policy in POLICIES}
            for mode in MODES}


def self_test():
    a, b, c, d = (dict(update=i, entry=1, keep=1) for i in range(1, 5))

    def offered(parent, candidate, action):
        return dict(incumbent=parent, action=action), candidate

    # The true parent stays fixed in matched mode, even after a shadow restoration.
    path = [offered(START, a, "A"), offered(a, b, "A"), offered(b, None, "F"),
            offered(b, c, "R"), offered(b, d, "A")]
    observations = ((-1, 3), (-2, -4), (0, 0), (0, -2), (0, 2))

    def values(p, idx):
        g, phase = divmod(idx, 2)
        z = Q(observations[g][phase] if p == path[g][1] else 0)
        return z + 1, z - 1

    def forbidden(*args):
        raise AssertionError("unexpected upper vote on a matched path")

    for policy, decisions in (("current", "11000"), ("never", "00000"),
                              ("always", "11011"), ("history", "10001"),
                              ("reversed", "11000")):
        rows = _trace(path, "matched", policy, forbidden, values)
        check([r["restore"] for r in rows] == [x == "1" for x in decisions], policy)
        check(rows[1]["parent"] == a and rows[3]["active"] == b, "fixed parent")
        check(rows[2]["level"] == (Q(1), Q(-1)), "failure still earns parent level")
        check([(r["monitor"], r["audit"]) for r in rows] == list(observations),
              "paired differences")
    # An identical delivery updates upper history, which survives the later restore.
    first = dict(a, entry="n")
    path = [offered(START, p, act) for p, act in
            zip((first, first, None, b, c), "ARFAA", strict=True)]

    def upper(p, g):
        return [Q(p == first)] * 8

    def monitor(p, i):
        value = (1 if i == 0 else -1) * Q(p != START and p != first or i == 0 and p == first)
        return value, value

    rows = _trace(path, "sequential", "current", upper, monitor)
    check("".join(r["action"] for r in rows) == "ARFAA", "upper history")
    check(all(r["active"] == first for r in rows), "restoration of displaced program")
    check([r["restore"] for r in rows] == [False, False, False, True, True], "restores")
    check(all(not rows[i]["monitor"] and not rows[i]["audit"] for i in (1, 2)),
          "identical and failed submissions")
    _random_test()


def _random_test():
    """Generate fixed-gate paths and verify scalar histories and timing by prefix sums."""
    rng = Random(6517)
    programs = [START] + [dict(update=i, entry="u", keep="u") for i in range(1, 5)]
    for _ in range(40):
        series = [[tuple(Q(rng.randint(-4, 4), 3) for _ in range(8)) for _ in range(5)]
                  for _ in programs]
        levels = [[tuple(Q(rng.randint(-2, 2), 2) for _ in range(2)) for _ in range(10)]
                  for _ in programs]
        path = []
        incumbent = 0
        for g in range(5):
            proposed = rng.choice([None, *range(len(programs))])
            if proposed is None:
                action = "F"
            else:
                diff = [x - y for x, y in zip(series[proposed][g], series[incumbent][g])]
                action = "R" if sum(diff[:4]) <= 0 else (
                    "W" if sum(diff[:4]) + 2 * sum(diff[4:6]) <= 0 else "A")
            path.append((dict(incumbent=programs[incumbent], action=action),
                         None if proposed is None else programs[proposed]))
            if action == "A":
                incumbent = proposed

        def offers(p, g):
            return series[programs.index(p)][g - 1]

        def follow(p, i):
            return levels[programs.index(p)][i]

        original = _trace(path, "matched", "never", offers, follow)
        check(original == _trace(path, "sequential", "never", offers, follow),
              "sequential no-restoration identity")
        for mode in MODES:
            for policy in POLICIES:
                rows = _trace(path, mode, policy, offers, follow)
                for i, r in enumerate(rows):
                    if mode == "sequential":
                        check(r["parent"] == (rows[i - 1]["active"] if i else START), "carry")
                    p = path[i][1]
                    parent = r["parent"]
                    check(r["level"] == follow(r["active"], 2 * i + 1), "selected version")
                    if p is None or p == parent:
                        check(not r["restore"] and not r["audit"] and not r["monitor"], "no-op")
                        continue
                    m, d = [(sum(follow(p, j)) - sum(follow(parent, j))) / 2
                            for j in (2 * i, 2 * i + 1)]
                    check((m, d) == (r["monitor"], r["audit"]), "monitor and audit")
                    past = sum(t["audit"] for t in rows[:i]
                               if t["monitor"] * m > 0 or t["monitor"] == m == 0)
                    decision = {"always": True, "never": False, "current": m < 0,
                                "history": m < -past, "reversed": m < past}[policy]
                    check(r["restore"] is decision, "past effects within monitoring stratum")
                    expected = p if r["action"] == "A" and not decision else parent
                    check(r["active"] == expected, "adoption")


if __name__ == "__main__":
    self_test()
    print("Passed synthetic restoration tests and 2,000 randomized policy slots.")
