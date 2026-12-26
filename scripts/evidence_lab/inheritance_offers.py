"""Describe every model offer on a common external calibration budget.

These comparisons are conditional on recorded histories. An offer declined in
development does not affect later state. No external label enters development.
"""
from __future__ import annotations

from collections import Counter
from math import fsum

from scripts.evidence_lab import inheritance_axes as axes, inheritance_transfer as transfer
from scripts.evidence_lab import trial_transfer as trials


METRICS = ("parent", "seed", "proposal", "retained", "historical_proposal")
GAINS = {"proposal": ("parent", "proposal"), "adaptation": ("seed", "proposal"),
         "retained": ("parent", "retained"), "selection": ("proposal", "retained")}


def _design(histories):
    transfer._compile(histories)
    programs, rules, indices, offers = {}, {}, {}, {}
    physical = {}
    for c in transfer.CHAINS:
        for arm in axes.ARMS:
            name = f"{c}-{arm}"
            offers[name] = []
            parent = None
            for g, event in enumerate(histories[name], 1):
                slot = f"g{g}-c{c}-"+("shared" if g == 1 else arm)
                if event["slot"] != slot or physical.setdefault(slot, event) != event:
                    raise ValueError("Mismatched model slot or shared first request")
                if event["inherited"] != parent:
                    raise ValueError("Inconsistent inherited generator")
                before = trials._rule(event["before"])
                program, proposal, error = event["generator"], event["proposal"], event["error"]
                if error is not None:
                    if not isinstance(error, str) or not error or program is not None or proposal is not None:
                        raise ValueError("Inconsistent failed offer")
                    action = "failed"
                    proposal = event["before"]
                    proposed = parent
                else:
                    action = event["action"]
                    if action not in ("accept", "reject", "rollback") or program is None:
                        raise ValueError("Unknown offer or decision")
                    proposed = program
                historical = trials._rule(proposal)
                rules[historical] = proposal
                retained = proposed if action == "accept" else parent
                if (event["retained"] != retained
                        or trials._rule(event["after"]) != (historical if action == "accept" else before)):
                    raise ValueError("Inconsistent retained state")
                targets = {}
                for label, generator in (("parent", parent), ("proposal", proposed), ("retained", retained)):
                    key = None
                    if generator is not None:
                        key = transfer._generator(generator)
                        programs[key] = generator
                    targets[label] = key
                seed = None if error else trials._rule(program["seed"])
                if seed is not None:
                    rules[seed] = program["seed"]
                indices[name, g] = targets, seed, historical
                offers[name].append(dict(slot=slot, generation=g, action=action, error=error,
                                         used_parent=bool(error), by_pair={k: [] for k in METRICS}))
                parent = retained
    return programs, rules, indices, offers


def _mean(values):
    return fsum(values)/len(values)


def _summarize(items):
    losses = {k: _mean([item["loss_pp"][k] for item in items]) for k in METRICS}
    gains = {k: _mean([item["gain_pp"][k] for item in items]) for k in GAINS}
    return dict(slots=len(items), failures=sum(item["used_parent"] for item in items),
                actions=dict(Counter(item["action"] for item in items)), loss_pp=losses, gain_pp=gains)


def analyse(histories, rows):
    """Rescore every proposal, parent and retained generator in both directions.

    Each ordered group pair supplies one loss per metric after averaging the
    two directions. All five generations remain visible, including shared G1.
    The seed and historical proposal receive no external recalibration.
    """
    trials._validate(rows)
    pairs = len(rows)//2
    if pairs < 30:
        raise ValueError("Expected at least 30 complete pairs")
    programs, rules, indices, offers = _design(histories)
    for i in range(pairs):
        a, b = (transfer._training(block["reviews"]) for block in rows[2*i:2*i+2])
        ab, fixed_ab = axes._direction(a, b, programs, rules)
        ba, fixed_ba = axes._direction(b, a, programs, rules)
        calibrated = {k: float((ab[k]+ba[k])/200) for k in ab}
        fixed = {k: float((fixed_ab[k]+fixed_ba[k])/200) for k in rules}
        for (name, g), (targets, seed, historical) in indices.items():
            values = {metric: calibrated[key] for metric, key in targets.items()}
            values["seed"] = values["parent"] if seed is None else fixed[seed]
            values["historical_proposal"] = fixed[historical]
            for metric, value in values.items():
                offers[name][g-1]["by_pair"][metric].append(value)
    for path in offers.values():
        for item in path:
            values = item["by_pair"]
            item["loss_pp"] = {k: _mean(v) for k, v in values.items()}
            item["gain_pp"] = {
                k: _mean([x-y for x, y in zip(values[a], values[b], strict=True)])
                for k, (a, b) in GAINS.items()
            }
    arms, by_action = {}, {}
    for arm in axes.ARMS:
        paths = [offers[f"{c}-{arm}"] for c in transfer.CHAINS]
        arms[arm] = [dict(generation=i+1, **_summarize(items))
                     for i, items in enumerate(zip(*paths, strict=True))]
        groups = {}
        for path in paths:
            for item in path:
                groups.setdefault(item["action"], []).append(item)
        by_action[arm] = {a: _summarize(items) for a, items in groups.items()}
    return dict(panel=dict(pairs=pairs, omitted=len(rows)%2,
                           physical=len({item["slot"] for path in offers.values() for item in path}),
                           linked=sum(map(len, offers.values()))),
                offers=offers, arms=arms, by_action=by_action,
                scope="Descriptive direct losses in percentage points. Positive proposal and retained "
                      "gains are relative to the recalibrated parent. Adaptation compares the seed "
                      "with the recalibrated offer. Selection compares the offer with the retained "
                      "generator. On failure the seed, proposal and retained entries use the "
                      "recalibrated parent, and historical_proposal uses the historical incumbent. "
                      "Each arm includes the same first request per chain.")
