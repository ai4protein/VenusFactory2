"""Spot check frozen updater decisions using an independent scalar interpreter.

Use the first feedback group and first available example of each starting
action within each panel. This deliberately samples votes, not all fits.
"""
from hashlib import sha256
import json
import math
import operator
from pathlib import Path

import bank
from bank import ac


OPERATORS = {
    "add": operator.add, "sub": operator.sub, "mul": operator.mul,
    "div": lambda x, y: 0.0 if abs(y) < 1e-9 else x/y,
    "min": min, "max": max, "abs": abs, "neg": operator.neg,
    "pos": lambda x, left, right: left if x > 0 else right,
}


def scalar(tree, values):
    if isinstance(tree, str):
        return values[tree]
    if isinstance(tree, list):
        name, *args = tree
        value = OPERATORS[name](*(scalar(arg, values) for arg in args))
        return min(1e6, max(-1e6, value))
    return float(tree)


def signal(pair):
    return sum(pair) / 200_000, abs(pair[1] - pair[0]) / 200_000


def cell(pair):
    return sum(pair) > 0, abs(sum(pair)) > abs(pair[1] - pair[0])


def baseline(parent, offer):
    """Integer comparisons also recover the hypothetical keep after refusal."""
    x, y = offer.a
    u, v = offer.b
    trial, keep = {
        "original": (x+y, x+y+u+v),
        "cautious": (2*(x+y)-abs(x-y), 2*(u+v)-abs(u-v)),
        "permissive": (2*(x+y)+abs(x-y), u+v),
    }[parent]
    return ("R" if trial <= 0 else "W" if keep <= 0 else "A"), keep > 0


def record_values(parent, record):
    vote, advance = baseline(parent, record.offer)
    if record.action != vote:
        raise ValueError("Historical vote inconsistent with the starting judge")
    b, c = sum(record.offer.b), sum(record.c)
    trial = b+c if advance else b
    best_trial = max(b, b+c)
    return {
        "refused": int(vote == "R"), "withdrawn": int(vote == "W"),
        "accepted": int(vote == "A"), "admitted": int(vote != "R"),
        "advance": int(advance), "entry_value": trial / 200_000,
        "continuation": c / 200_000,
        "missed": max(0, best_trial) / 200_000 if vote == "R" else 0,
        "harmful": max(0, -best_trial) / 200_000 if vote != "R" else 0,
        "premature": (best_trial-b) / 200_000 if vote == "W" else 0,
        "kept_loss": (best_trial-b-c) / 200_000 if vote == "A" else 0,
        "miss_terminal": max(0, c) / 200_000 if vote != "A" else 0,
        "bad_terminal": max(0, -c) / 200_000 if vote == "A" else 0,
    }


def sequential(values):
    total = 0.0
    for value in values:
        total += value
    return total


def vote(parent, program, case, records=None, *, accumulate=math.fsum):
    """Return the action and pre-rounding scores of the stages actually visited."""
    current = {}
    scores = []
    past = [(r.offer, record_values(parent, r)) for r in records or ()]
    for stage in ("trial", "keep"):
        if stage == "trial":
            a, s = signal(case.a)
            current.update(a=a, s=s)
            base = {"original": a, "cautious": a-s/2, "permissive": a+s/2}[parent]
        else:
            b, t = signal(case.b)
            current.update(b=b, t=t)
            base = {"original": a+b, "cautious": b-t/2, "permissive": b}[parent]
        weights = []
        for old, _ in past:
            a0, s0 = signal(old.a)
            info = dict(current, a0=a0, s0=s0, same_a=float(cell(old.a) == cell(case.a)))
            if stage == "keep":
                b0, t0 = signal(old.b)
                info.update(b0=b0, t0=t0, same_b=float(cell(old.b) == cell(case.b)))
            weight = scalar(program[stage+"_weight"], info)
            weights.append(min(1.0, max(0.0, weight)))
        top = max(weights, default=0.0)
        ess = 0.0
        if top > 0:
            scaled = [w/top for w in weights]
            mass = accumulate(scaled)
            ess = mass*mass / accumulate(v*v for v in scaled)
        stats = dict(current, observed=float(bool(past)), n=accumulate(weights), ess=ess, parent=base)
        for field in ac.TERMS:
            stats[field] = accumulate(w*row[field] for w, (_, row) in zip(weights, past, strict=True))
        raw = base + scalar(program[stage+"_delta"], stats)
        score = max(-1e6, min(1e6, raw))
        scores.append(score)
        if round(score*1e9) <= 0:
            return ("R" if stage == "trial" else "W"), scores
    return "A", scores


def verify(batch, formulas):
    if not formulas or len(set(formulas)) != len(formulas):
        raise ValueError("Expected the distinct evaluation formulas")
    programs = [ac.parse(formula) for formula in formulas]
    coverage, differences, unstable = {}, [], []
    actions = []
    margins = []
    for panel, first in (("first", 40), ("second", 50)):
        offers = batch(3, range(first, first+10)).offers
        for parent in ("original", "cautious", "permissive"):
            positions = dict.fromkeys("RWA")
            for index, case in enumerate(offers):
                action, _ = baseline(parent, case)
                if positions[action] is None:
                    positions[action] = index
            coverage[f"{panel}/{parent}"] = positions
            for mode in ("linked", "reassigned", "absent"):
                records = None if mode == "absent" else bank.evidence(parent, batch(2, [30]), mode)
                for number, text in enumerate(formulas):
                    # Match the full batch used for evaluation, including its chunking.
                    target = ac.votes(ac.Update(parent, text, records), offers)
                    for original, i in positions.items():
                        if i is None:
                            continue
                        args = parent, programs[number], offers[i], records
                        expected, scores = vote(*args)
                        ordinary, _ = vote(*args, accumulate=sequential)
                        actions.append(expected)
                        margins.extend(abs(score*1e9 - 0.5) for score in scores)
                        key = [panel, parent, mode, number, original, i]
                        if expected != target[i]:
                            differences.append(key + [expected, target[i]])
                        if expected != ordinary:
                            unstable.append(key + [expected, ordinary])
    if not actions:
        raise ValueError("Empty scoring panels")
    return dict(formulas=len(formulas), positions=coverage, first_fit=30,
                sampled_votes=len(actions), visited_stages=len(margins),
                scalar_sha256=sha256("".join(actions).encode("ascii")).hexdigest(),
                closest_half_unit_distance=min(margins), at_half_unit=margins.count(0.0),
                scalar_vector_disagreements=differences, summation_disagreements=unstable)


if __name__ == "__main__":
    path = Path(__file__).with_name("results.json")
    if not path.is_file() or path.is_symlink():
        raise ValueError("Expected the completed evaluation")
    formulas = json.loads(path.read_bytes(), object_pairs_hook=ac.r.unique)["formulas"]
    report = verify(bank.load()[0], formulas)
    print(json.dumps(report, indent=2))
    if report["scalar_vector_disagreements"] or report["summation_disagreements"]:
        raise SystemExit("Sample contains decision discrepancies")
