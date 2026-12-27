"""Independent scalar audit of the frozen development evaluation.

Reuse the public development matrix and the formula interpreter. Rebuild
the parent, outcome rotations, costs, weights and trajectory arithmetic here.
No pilot, model request, assessment data or generated code is used.
"""
from fractions import Fraction
from hashlib import sha256
import json
from math import isfinite, lcm
from pathlib import Path

import bank
from bank import ac


HERE = Path(__file__).resolve().parent
PARENTS = ("original", "cautious", "permissive")
MAIN = ("inherit", "restart", "sham")
EXTRA = ("repeat", "resetdraw")
MODES = ("linked", "reassigned", "absent")
PATHS = range(4)


def require(condition, name):
    if not condition:
        raise ValueError("Audit disagreement at " + name)


def wire(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def parent_action(parent, offer):
    x, y = offer.a
    u, v = offer.b
    enter, stay = {
        "original": (x+y, x+y+u+v),
        "cautious": (2*(x+y)-abs(x-y), 2*(u+v)-abs(u-v)),
        "permissive": (2*(x+y)+abs(x-y), u+v),
    }[parent]
    return "R" if enter <= 0 else ("A" if stay > 0 else "W")


def histories(parent, batch):
    """One rotation per source and original action on a single journal group."""
    fits = dict(linked=[], reassigned=[], absent=[None])
    for group in range(30, 40):
        data = batch(2, [group])
        actions = [parent_action(parent, row) for row in data.offers]
        strata = {}
        for i, (row, label) in enumerate(zip(data.offers, actions, strict=True)):
            require(row.key == f"{group}/{row.proposal}", "case ID")
            strata.setdefault((row.source, label), []).append(i)
        moved = [None] * len(actions)
        for subset in strata.values():
            order = sorted(subset, key=lambda i: sha256(
                f"action-credit-v1/{group}/{data.offers[i].proposal}".encode()).digest())
            for position, donor in enumerate(order):
                moved[order[position-1]] = donor
        for mode, indices in (("linked", range(len(actions))), ("reassigned", moved)):
            records = tuple(ac.r.Feedback(row, actions[i], data.outcomes[data.offers[indices[i]].key])
                            for i, row in enumerate(data.offers))
            fits[mode].append(records)
    return fits


def blocks(parent, data):
    """Each block has one source and one journal group, irrespective of its size."""
    groups = {}
    for i, row in enumerate(data.offers):
        b, c = sum(row.b), sum(data.outcomes[row.key])
        best = max(0, b, b+c)
        losses = {"R": best, "W": best-b, "A": best-b-c}
        groups.setdefault((row.journals, row.source), []).append(
            (i, parent_action(parent, row), losses))
    require(len(groups) == 30 and len({s for _, s in groups}) == 3 and
            len({g for g, _ in groups}) == 10, "10 by 3 crossed scoring allocation")
    unit = lcm(*(len(block) for block in groups.values()))
    return unit, list(groups.values())


def replay(parent, program, inputs, offers, allocation):
    unit, groups = allocation
    votes, net = [], []
    delta = {k: [0, 0] for k in "RWA"}
    changed = 0
    for history in inputs:
        actions = ac.votes(ac.Update(parent, program, history), offers)
        require(len(actions) == len(offers), "ballot count")
        votes.extend(actions)
        gain = 0
        for group in groups:
            weight = unit // len(group)
            for i, before, losses in group:
                after = actions[i]
                if after != before:
                    changed += weight
                    value = weight * (losses[before] - losses[after])
                    gain += value
                    delta[before][int(value < 0)] += abs(value)
        net.append(gain)
    total = unit * len(groups)
    digest = sha256("".join(votes).encode("ascii")).hexdigest()
    exact = dict(hash=digest, net=net, corrections=delta, changed=changed,
                 total_weight=total*len(inputs), divisor_per_fit=400_000*total)
    return exact, Fraction(sum(net), 400_000 * total * len(inputs))


def series(lines, by_formula, kind, identity):
    """Compute each contrast within path and parent before taking any means."""
    results = {}
    arms = MAIN + EXTRA if kind == "submitted" else MAIN
    for path in PATHS:
        for parent in PARENTS:
            def score(row):
                key = row[kind]
                if kind == "submitted" and key is None:
                    key = identity
                return by_formula[parent, key]

            traj = {arm: [score(r) for r in lines[f"{path}-{arm}"]] for arm in arms}
            differences = {}
            for arm in MAIN:
                x = traj[arm]
                differences[arm] = [subtract(x[2], x[0]), subtract(x[4], x[2])]
            comparisons = {"increment": differences["inherit"]}
            for other in ("restart", "sham"):
                comparisons["vs_" + other] = [subtract(x, y) for x, y in zip(
                    differences["inherit"], differences[other], strict=True)]
            if kind == "submitted":
                repeat, reset = traj["repeat"][0], traj["resetdraw"][0]
                comparisons.update(
                    redraw_vs_G3=[subtract(repeat, traj["inherit"][2])],
                    redraw_vs_resetdraw=[subtract(repeat, reset)],
                    repeat_vs_inherit=[subtract(repeat, traj["inherit"][4])],
                    resetdraw_vs_restart=[subtract(reset, traj["restart"][4])])
            for label, curves in (("trajectory", traj), ("comparisons", comparisons)):
                for arm, curve in curves.items():
                    results.setdefault((label, arm), {})[path, parent] = curve

    expected = {"trajectory": {}, "comparisons": {}}
    for (label, arm), table in results.items():
        def average(paths, parents):
            cells = [table[i, p] for i in paths for p in parents]
            return [[sum(column)/len(cells) for column in zip(*stage, strict=True)]
                    for stage in zip(*cells, strict=True)]

        pooled = average(PATHS, PARENTS)
        by_parent = list(map(list, zip(*(average(PATHS, [p]) for p in PARENTS), strict=True)))
        by_path = [average([i], PARENTS) for i in PATHS]
        expected[label][arm] = dict(overall=pooled, by_parent=by_parent, by_path=by_path)
    return expected


def subtract(x, y):
    return tuple(a-b for a, b in zip(x, y, strict=True))


def deviations(expected, actual, key):
    if isinstance(expected, dict):
        require(type(actual) is dict and expected.keys() == actual.keys(), key)
        for k, value in expected.items():
            yield from deviations(value, actual[k], key + "/" + k)
    elif isinstance(expected, list):
        require(type(actual) is list and len(expected) == len(actual), key)
        for i, value in enumerate(expected):
            yield from deviations(value, actual[i], key + "/" + str(i))
    else:
        require(type(actual) is float and isfinite(actual), key)
        error = abs(float(expected) - actual)
        require(error <= 1e-12, key)
        yield error


def verify(batch, ledger, report):
    lines = ledger["lines"]
    require(set(lines) == {f"{p}-{arm}" for p in PATHS for arm in MAIN + EXTRA}, "paths")
    for key, rows in lines.items():
        schedule = [5] if key.split("-")[1] in EXTRA else [1, 2, 3, 4, 5]
        require([row["generation"] for row in rows] == schedule, "generation order")
    fixed = dict(identity=wire(ac.parse(ac.IDENTITY)), signed=wire(ac.parse(ac.SIGNED)))
    submitted = {row["submitted"] for rows in lines.values() for row in rows} - {None}
    formulas = sorted(set(fixed.values()) | {wire(ac.parse(x)) for x in submitted})
    require(formulas == report["formulas"] and list(PARENTS) == report["parents"], "registry")
    require(report["metrics"] == ["U", "P", "Z", "D", "U-Z"], "metrics")
    require(wire(report["controls"]) == wire({k: formulas.index(v) for k, v in fixed.items()}),
            "controls")
    fits = {parent: histories(parent, batch) for parent in PARENTS}
    errors = []
    hashes = returns = 0
    for panel, first in (("first", 40), ("second", 50)):
        data = batch(3, range(first, first+10))
        by_formula = {}
        scores = report[panel]["scores"]
        require(set(scores) == set(PARENTS), "parent roster")
        for parent in PARENTS:
            allocation = blocks(parent, data)
            require(set(scores[parent]) == {str(i) for i in range(len(formulas))}, "score roster")
            for i, program in enumerate(formulas):
                profile = scores[parent][str(i)]
                require(set(profile) == set(MODES), "feedback modes")
                values = []
                for mode in MODES:
                    exact, value = replay(parent, program, fits[parent][mode], data.offers, allocation)
                    require(wire(exact) == wire(profile[mode]), f"{panel}/{parent}/{i}/{mode}")
                    values.append(value)
                    hashes += 1
                    returns += len(exact["net"])
                u, p, z = values
                by_formula[parent, program] = (u, p, z, u-p, u-z)
        for kind in ("submitted", "installed"):
            expected = series(lines, by_formula, kind, fixed["identity"])
            errors.extend(deviations(expected, report[panel][kind], panel + "/" + kind))
    return dict(formulas=len(formulas), behavior_hashes=hashes, fit_returns=returns,
                means=len(errors), max_abs_error=max(errors))


def main():
    def read(name):
        path = HERE / name
        require(path.is_file() and not path.is_symlink(), name)
        return json.loads(path.read_bytes(), object_pairs_hook=ac.r.unique)

    ledger, report = read("ledger.json"), read("results.json")
    batch, _ = bank.load()
    print(json.dumps(verify(batch, ledger, report), indent=2))


if __name__ == "__main__":
    main()
