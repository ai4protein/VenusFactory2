"""A bounded period investigator. The only editable state is a three-slot astronomy rulebook."""

from __future__ import annotations

import math
from collections import Counter

from .observations import SIDEREAL, require

BASE = "peak"
FOUNDER = ("fold", "odd_even", "short")
# An edit decides which period estimate to use, given a stellar light curve.
# Each list has at least five distinct edits, so two alternatives remain
# available even if the parent uses three of them.
PROBES = {
    "twice": ("faint_tail", "short_fold", "parity_fold", "short", "odd_even", "faint_fold", "long_orbit"),
    "half": ("half_fold", "symmetric", "harmonics", "fold", "parity_fold"),
    "sidereal": ("fold", "parity_fold", "faint_fold", "short_fold", "harmonics"),
    "other": ("harmonics", "faint_tail", "fold", "symmetric", "long_orbit"),
}


def period(curve, edit):
    if "failure" in curve:
        return None
    f, d = curve["frequency"], curve["dispersion"]
    best = min(range(len(f)), key=lambda j: d[j][0])
    peak, folded = 1 / f[0], 1 / f[best]
    if edit == BASE:
        return peak
    if edit == "fold":
        return folded
    if edit == "odd_even":
        return peak * (2 if d[0][1] < 0.85 * d[0][0] else 1)
    if edit == "short":
        return peak * (2 if peak < 0.2 else 1)
    if edit == "faint_tail":
        return peak * (2 if curve["skew"] > 0.25 else 1)
    if edit == "short_fold":
        return folded * (2 if folded < 0.24 else 1)
    if edit == "parity_fold":
        return folded * (2 if d[best][1] < 0.95 * d[best][0] else 1)
    if edit == "faint_fold":
        return folded * (2 if curve["skew"] > 0 else 1)
    if edit == "long_orbit":
        return 2 * peak
    if edit == "half_fold":
        return folded * (0.5 if d[best][2] < 0.95 * d[best][0] else 1)
    if edit == "symmetric":
        return peak * (0.5 if d[0][2] < 0.9 * d[0][0] else 1)
    if edit == "harmonics":
        j, k = min(((j, k) for j in range(len(f)) for k in range(3)), key=lambda jk: d[jk[0]][jk[1]])
        return (1, 2, 0.5)[k] / f[j]
    raise ValueError("Unknown orbital hypothesis")


def diagnostic(estimate, reference):
    """A harmonic or a one-sidereal-day alias is still a strict miss."""
    if estimate is None or not math.isfinite(estimate) or estimate <= 0:
        return "no_solution"
    if abs(estimate / reference - 1) <= 0.001:
        return "hit"
    if abs(estimate / (reference / 2) - 1) <= 0.001:
        return "twice"
    if abs(estimate / (reference * 2) - 1) <= 0.001:
        return "half"
    if abs(abs(1 / estimate - 1 / reference) - SIDEREAL) <= 0.01:
        return "sidereal"
    return "other"


def attempt(edit, stars, curves, truth):
    estimates = [period(curves[i], edit) for i in stars]
    outcomes = [diagnostic(p, t) for p, t in zip(estimates, truth, strict=True)]
    return {"solver": edit, "periods": estimates, "outcomes": outcomes, "hits": outcomes.count("hit")}


def update(parent, menu, stars, curves, truth):
    """One inference-budgeted update. The first maximum wins, starting with the parent."""
    require(len(menu) == len(set(menu)) == 3, "Invalid inquiry allowance")
    tests = [attempt(s, stars, curves, truth) for s in (parent, *menu)]
    chosen = max(range(4), key=lambda j: tests[j]["hits"])
    return {"menu": list(menu), "tests": tests, "chosen": chosen, "solver": tests[chosen]["solver"]}


def revise(current, tried):
    """Diagnose errors of the selected solver, then rewrite the weakest investigation slot."""
    winner = current["tests"][current["chosen"]]
    counts = Counter(winner["outcomes"])
    kind = max(PROBES, key=lambda k: counts[k]) if any(counts[k] for k in PROBES) else "other"
    menu = current["menu"]
    weakest = min(range(3), key=lambda j: (current["tests"][j + 1]["hits"], -j))
    candidates = [edit for edit in PROBES[kind] if edit not in menu]
    # Prefer previously untried hypotheses within the diagnosed family.
    candidates.sort(key=lambda edit: tried[edit])
    return kind, weakest, candidates[:2]


def step(state, calibration, check, curves, known, frozen):
    solver, menu = state["solver"], state["menu"]
    actual = [known[i] for i in calibration]
    old = update(solver, menu, calibration, curves, actual)
    tried = Counter(state["examined"])
    kind, slot, edits = revise(old, tried)
    trials = [old]
    for edit in edits:
        other = menu.copy()
        other[slot] = edit
        trials.append(update(solver, other, calibration, curves, actual))
    # No selection-star information was available when constructing the three trials.
    for trial in trials:
        trial["check"] = attempt(trial["solver"], check, curves, [known[i] for i in check])
    preferred = max(range(3), key=lambda i: trials[i]["check"]["hits"])
    chosen = 0 if frozen else preferred
    winner = trials[chosen]
    new = {"solver": winner["solver"], "menu": winner["menu"], "examined": state["examined"] + edits}
    return {
        "calibration": calibration,
        "selection": check,
        "parent": state,
        "error": kind,
        "slot": slot,
        "trials": trials,
        "preferred": preferred,
        "adopted": chosen,
        "child": new,
    }


def lineage(stars, curves, known, frozen):
    current = {"solver": BASE, "menu": list(FOUNDER), "examined": []}
    states = [current]
    steps = []
    for k in range(3):
        block = stars[24 * k : 24 * k + 24]
        trial = step(current, block[:12], block[12:], curves, known, frozen)
        steps.append(trial)
        current = trial["child"]
        states.append(current)
    return {"states": states, "steps": steps}


def train(stars, curves, known):
    require(len(stars) == 72 and len(set(stars)) == 72 and set(stars) == set(known), "Expected 72 history objects")
    return {key: lineage(stars, curves, known, key == "fixed") for key in ("evolving", "fixed")}


def predict(history, adaptation, evaluation, curves, known):
    past = {i for s in history["evolving"]["steps"] for i in s["calibration"] + s["selection"]}
    require(len(past) == 72 and past.isdisjoint(adaptation + evaluation), "Historical object reused")
    require(
        len(adaptation) == 16 and len(evaluation) == 40 and len(set(adaptation + evaluation)) == 56,
        "Wrong or overlapping adaptation and test sets",
    )
    require(set(known) == set(adaptation), "Only adaptation references are permitted")
    refs = [known[i] for i in adaptation]
    generations = []
    for g, state in enumerate(history["evolving"]["states"]):
        # The solver and the trial allowance are reset even if the parent is already excellent.
        menu = state["menu"]
        changes = [update(BASE, menu, adaptation, curves, refs[k:] + refs[:k]) for k in range(16)]
        founder = update(BASE, FOUNDER, adaptation, curves, refs)
        selected = {
            "updated": [changes[0]["solver"]],
            "frozen": [founder["solver"]],
            "permuted": [t["solver"] for t in changes[1:]],
            "uniform": menu,
            "parent": [state["solver"]],
            "fixed_parent": [history["fixed"]["states"][g]["solver"]],
            "base": [BASE],
        }
        periods = {
            solver: [period(curves[uid], solver) for uid in evaluation]
            for solver in sorted({s for group in selected.values() for s in group})
        }
        generations.append({"generation": g, "changes": changes, "founder": founder, "arms": selected, "days": periods})
    return {"adaptation": adaptation, "evaluation": evaluation, "generations": generations}
