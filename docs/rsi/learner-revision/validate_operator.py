"""Post-hoc scalar audit of the 39 operator submissions and 45 path decisions.

Run with --self-test (no data loaded) or with the path to a public operator.json.
Only the static calibration fits and the independent gate interpreter are reused.
The audit does not inspect private writer output or evaluate the final ten groups.
"""

import argparse
from collections import Counter
from copy import deepcopy
from fractions import Fraction as Q
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path[:0] = [str(ROOT / "learner-revision"), str(ROOT / "live-revision")]
import refit
from second_gate import decide


START = {"update": "step", "entry": "u", "keep": "u"}
ARMS = ("linked", "masked", "reassigned")
SCALE = 1_000_000
ZERO = Q()


def check(ok, where):
    if not ok:
        raise ValueError(where)


def wire(obj):
    return json.dumps(obj, allow_nan=False, separators=(",", ":"), sort_keys=True)


def unique(items):
    out = dict(items)
    check(len(out) == len(items), "duplicate JSON key")
    return out


def evaluate(tree, values):
    """Interpret the coefficient-change tree with rational arithmetic."""
    nodes = 0

    def walk(t, depth):
        nonlocal nodes
        nodes += 1
        check(nodes <= 48 and depth <= 8, "update expression size")
        if type(t) is str:
            check(t in values, "update leaf")
            return values[t]
        if type(t) in (float, int):
            check(-8 <= t <= 8, "update constant range")
            v = Q(str(t))
            check(SCALE % v.denominator == 0, "update constant precision")
            return v
        check(type(t) is list and t and type(t[0]) is str, "update node")
        op = t[0]
        check(len(t) == {"ifpos": 4, "abs": 2}.get(op, 3), "update arity")
        args = [walk(sub, depth + 1) for sub in t[1:]]
        if op == "ifpos":
            return args[1] if args[0] > 0 else args[2]
        if op == "abs":
            return abs(args[0])
        a, b = args
        if op == "div":
            result = a / b if abs(b) >= Q(1, SCALE) else ZERO
        elif op == "mul":
            result = a * b
        elif op == "add":
            result = a + b
        elif op == "sub":
            result = a - b
        elif op == "min":
            result = min(a, b)
        elif op == "max":
            result = max(a, b)
        else:
            raise ValueError("update operator")
        return min(Q(32), max(Q(-32), result))

    return walk(tree, 1)


def source_features(parent, joint, singles):
    result = []
    for axis, w in enumerate(parent):
        deltas = [Q(v[axis] - w, SCALE) for v in singles]
        steps = {k: Q(v[axis] - w, SCALE) for k, v in joint.items()}
        result.append(dict(steps, axis=Q(axis), w=Q(w, SCALE), low=min(deltas),
                           high=max(deltas), mean=sum(deltas) / 3,
                           spread=max(deltas) - min(deltas)))
    return tuple(result)


def revise(tree, features):
    return tuple(min(SCALE, max(-SCALE, int(f["w"] * SCALE)
                                + round(evaluate(tree, f) * SCALE))) for f in features)


def inputs():
    data = refit.load()
    reference, schedule = refit.allocate()
    result = []
    for predictor in ("adjusted", "title"):
        bank = refit.journals(data, predictor)
        w = refit.solve(refit.aggregate(bank, reference), Q(1, 1000), (0, 0, 0))
        groups = []
        for source, target in schedule[:40]:
            stats = refit.aggregate(bank, source)
            joint = {k: refit.solve(stats, Q(1, d), w)
                     for k, d in (("light", 1000), ("step", 100), ("strong", 10))}
            singles = [refit.solve(refit.aggregate(bank, (j,)), Q(1, 100), w)
                       for j in source]
            targets = tuple((bank[j], halves(w, bank[j])) for j in target)
            groups.append((source_features(w, joint, singles), targets))
        result.append(groups)
    return result


def halves(weights, journal):
    """Integer billionths. Round the correction and then each block-half gain."""
    totals = [0] * 6
    for block in journal:
        deltas = []
        for f in block.inputs:
            z = sum(v * w for v, w in zip(f, weights, strict=True)) / 100
            deltas.append(min(10000, max(-10000, round(z))))
        for h, period in enumerate(block.tests):
            numerator = sum(10000 * l * d - q * d * d
                            for d, (l, q) in zip(deltas, period, strict=True))
            rounded = (abs(numerator) + 50_000_000) // 100_000_000
            totals[h] += rounded if numerator >= 0 else -rounded
    return totals


def signals(weights, journal, baseline):
    diffs = [Q(new - old, 200_000 * len(journal))
             for new, old in zip(halves(weights, journal), baseline, strict=True)]
    return diffs[0], diffs[1], diffs[2] + diffs[3], diffs[4] + diffs[5]


def ballot(program, history, offer):
    x, y, b, c = offer
    gate = {key: program[key] for key in ("entry", "keep")}
    trial, keep = decide(gate, history, x, y, b)
    return (x + y > 0, trial, keep, b, c)


def returns(program, generation, banks):
    """One fresh lower trajectory per predictor. No sequential votes within a trio."""
    scores = [ZERO] * 8
    start = 8 * (generation - 1)
    for groups in banks:
        history = ()
        for i, (features, targets) in enumerate(groups[start:start + 8]):
            weights = revise(program["update"], features)
            votes = tuple(ballot(program, history, signals(weights, *target))
                          for target in targets)
            for _, trial, keep, b, c in votes:
                if trial:
                    scores[i] += (b + keep * c) / 12  # half reward, six journal votes
            history += votes
    return scores


def pair(new, old):
    diffs = [v - u for v, u in zip(new, old, strict=True)]
    return tuple((diffs[i] + diffs[i + 1]) / (4 if i < 4 else 2)
                 for i in range(0, 8, 2))


def slot(g, s, arm):
    return f"g{g}-s{s}-" + ("common" if g == 1 else arm)


def replay(report, banks):
    slots, paths = report["slots"], report["paths"]
    expected = {slot(g, s, a) for g in range(1, 6) for s in range(3) for a in ARMS}
    check(set(slots) == expected, "expected 39 slots")
    check(set(paths) == {f"{s}-{a}" for s in range(3) for a in ARMS}, "path names")
    check(len(banks) == 2 and all(len(b) == 40 for b in banks), "development groups")
    cache = {}
    counts = Counter()

    def scores(p, g):
        key = (wire(p), g)
        if key not in cache:
            cache[key] = returns(p, g, banks)
        return cache[key]

    for s in range(3):
        for arm in ARMS:
            name = f"{s}-{arm}"
            history = ()
            parent = START
            rows = paths[name]
            check(type(rows) is list and len(rows) == 5, name + " length")
            for g, row in enumerate(rows, 1):
                key = slot(g, s, arm)
                where = f"{name}/{key} "
                check(row["slot"] == key, where + "assignment")
                candidate = slots[key]["program"]
                action, offers, vote = "F", None, None
                if candidate is not None:
                    check(type(candidate) is dict and set(candidate) == set(START),
                          where + "program schema")
                    numbers = pair(scores(candidate, g), scores(parent, g))
                    offers = list(map(str, numbers))
                    h = ballot(parent, history, numbers)
                    history += (h,)
                    early, trial, keep, b, c = h
                    vote = [early, trial, keep, str(b), str(c)]
                    action = "R" if not trial else "A" if keep else "W"
                    if action == "A":
                        parent = candidate
                for field, value in (("offers", offers), ("action", action),
                                     ("vote", vote), ("installed", parent)):
                    check(field in row and wire(row[field]) == wire(value), where + field)
                counts[action] += 1
    return {"slots": len(slots), "paths": len(paths), "rows": sum(counts.values()),
            "actions": dict(counts), "distinct_lower_replays": len(cache)}


def validate(report):
    """Validate the complete public report. Raise on the first inconsistent field."""
    return replay(report, inputs())


def self_test():
    z = (0, 0, 0)
    f = source_features(z, dict(light=z, step=z, strong=z), [z] * 3)
    unit = (Q(1), ZERO, ZERO)
    blank = ((0, 0),) * 3
    block = refit.Block((unit,) * 3, (((100000, 0), *blank[1:]),) * 6)
    target = ((block,), [0] * 6)
    banks = [[(f, (target,) * 3)] * 40 for _ in range(2)]
    yes = dict(update=1, entry=1, keep=1)
    no = dict(update=-1, entry=1, keep=1)
    withdraw = dict(update=-1, entry=1, keep=0)
    # Manually derived returns: yes=1, no=-1, withdraw=-1/2, starting rule=0.
    scenarios = [
        [(yes, 1, "A"), (withdraw, Q(-3, 2), "A"), (yes, Q(3, 2), "W"),
         (None, None, "F"), (yes, Q(3, 2), "W")],
        [(None, None, "F"), (yes, 1, "A"), (None, None, "F"),
         (yes, 0, "A"), (yes, 0, "A")],
        [(no, -1, "R"), (no, -1, "R"), (START, 0, "R"),
         (yes, 1, "A"), (no, -2, "A")],
    ]
    report = {"paths": {}, "slots": {}}
    for s, sequence in enumerate(scenarios):
        for arm in ARMS:
            rows = []
            parent = START
            for g, (program, diff, act) in enumerate(sequence, 1):
                key = slot(g, s, arm)
                report["slots"][key] = {"program": program}
                if act == "A":
                    parent = program
                vote = offers = None
                if diff is not None:
                    v = Q(diff)
                    offers = list(map(str, (v / 2, v / 2, v, v)))
                    vote = [v > 0, act != "R", act == "A", str(v), str(v)]
                rows.append(dict(slot=key, vote=vote, offers=offers, action=act, installed=parent))
            report["paths"][f"{s}-{arm}"] = rows
    summary = replay(report, banks)
    check(summary["actions"] == {"A": 21, "R": 9, "W": 6, "F": 9}, "action counts")
    check(evaluate(["div", 1, 0.000001], {}) == 32, "inclusive division threshold")
    check(evaluate(["div", 1, ["div", 0.000001, 2]], {}) == 0, "small division")
    check(revise(["div", 0.000003, 2], f) == (2, 2, 2), "nearest even")
    check(revise(["ifpos", "axis", -3, 5], f) == (SCALE, -SCALE, -SCALE), "clip")
    check(pair(list(map(Q, range(8))), [ZERO] * 8) == (Q(1, 4), Q(5, 4), Q(9, 2), Q(13, 2)),
          "replacement periods")
    cold = dict(update=1, entry=["sub", 1, "n"], keep=1)
    check(returns(cold, 1, banks) == [1] + [0] * 7, "synchronous votes")
    for field, bad in (("offers", ["0"] * 4), ("vote", [True, True, True, "3/2", "3/2"]),
                       ("action", "A"), ("installed", yes), ("slot", "g3-s1-masked")):
        example = deepcopy(report)
        example["paths"]["0-linked"][2][field] = bad
        try:
            replay(example, banks)
        except ValueError as exc:
            check(str(exc).endswith(field if field != "slot" else "assignment"), "wrong error")
        else:
            raise AssertionError(f"undetected change in {field}")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path, nargs="?")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test == bool(args.report):
        parser.error("supply either --self-test or a public operator.json")
    result = self_test() if args.self_test else validate(
        json.loads(args.report.read_text(encoding="utf-8"), object_pairs_hook=unique))
    print(wire(result))
