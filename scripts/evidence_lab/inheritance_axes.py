"""Fixed-seed search diagnostics for the inheritance study.

The archived decisions remain fixed. A change to the generator's axis can
alter calibration, but cannot affect which generators were admitted earlier.
All reported comparisons are descriptive and keep both directions of a pair
together. No external loss determines the choice of comparator.
"""
from __future__ import annotations

from math import fsum, isclose

from scripts.evidence_lab import inheritance_transfer as transfer, score_inheritance as scoring
from scripts.evidence_lab import trial_transfer as trials


policy = transfer.policy
ARMS = ("active", "frozen", "state")
GENERATIONS = range(6)
GATE = [1000, 0]+[0]*9
CARRY = [0, 10]+[0]*9
LOSSES = ("zero", "axis", "first", "raw_axis", "raw_generator", "gate", "carry")
METRICS = (*LOSSES, "direct", "seed", "adaptation", "axis_gain", "acquisition_gain",
           "refinement_gain", "axis_vs_raw", "axis_vs_gate", "axis_vs_carry")


def _design(histories):
    programs, seeds, slots = {}, {}, {}
    counts = {arm: [dict(missing=0, retained=0, first_acquired=0, changed_axis=0,
                         differs_from_first=0, raw_unavailable=0) for _ in GENERATIONS]
              for arm in ARMS}

    def register(program):
        if program is None:
            return None
        key = transfer._generator(program)
        programs[key] = program
        return key

    def fixed(axis):
        # One calibration block makes the historical window immaterial.
        return register(dict(seed=policy.START, axis=axis, window=1))

    gate, carry = fixed(GATE), fixed(CARRY)
    for c in transfer.CHAINS:
        shared = histories[f"{c}-active"][0]
        raw = shared["generator"]
        if (raw is None) != bool(shared["error"]):
            raise ValueError("Inconsistent first generator and status")
        raw_generator = register(raw)
        raw_axis = fixed(raw["axis"]) if raw is not None else None
        for arm in ARMS:
            label = f"{c}-{arm}"
            path = histories[label]
            if any(path[0][k] != shared[k] for k in ("generator", "retained", "error")):
                raise ValueError("Model paths must share the first request")
            first = previous = None
            for g in GENERATIONS:
                program = None if g == 0 else path[g-1]["retained"]
                current = None if program is None else fixed(program["axis"])
                seed = policy.START if program is None else program["seed"]
                seed_key = trials._rule(seed)
                seeds[seed_key] = seed
                status = counts[arm][g]
                status["raw_unavailable"] += int(raw is None)
                if current is None:
                    if first is not None:
                        raise ValueError("A retained generator cannot disappear")
                    status["missing"] += 1
                else:
                    if first is None:
                        first = current
                        status["first_acquired"] += 1
                    status["retained"] += 1
                    status["changed_axis"] += int(previous is not None and previous != current)
                    status["differs_from_first"] += int(current != first)
                slots[label, g] = (seed_key, dict(zero=None, axis=current, first=first,
                                                    raw_axis=raw_axis, raw_generator=raw_generator,
                                                    gate=gate, carry=carry))
                previous = current
    return programs, seeds, slots, counts


def _direction(calibration, test, programs, seeds):
    # Fit on the calibration group only. Cache test costs of identical rules.
    fitted = {k: policy.propose(program, [calibration])[0] for k, program in programs.items()}
    fitted[None] = policy.START
    cache = {key: policy.cost(rule, test) for key, rule in seeds.items()}
    losses = {}
    for key, rule in fitted.items():
        rule_key = trials._rule(rule)
        if rule_key not in cache:
            cache[rule_key] = policy.cost(rule, test)
        losses[key] = cache[rule_key]
    return losses, cache


def _decomposition(means):
    """Changes since G1, optionally subtracting the same change in a control."""
    output = {}
    for control in ("g1", "frozen", "state"):
        def change(metric):
            a = means["active"][metric]
            if control == "g1":
                return a[5]-a[1]
            b = means[control][metric]
            return fsum((a[5], -a[1], -b[5], b[1]))

        output[control] = dict(seed_loss_change=change("seed"), direct_gain=-change("direct"),
                               adaptation_change=change("adaptation"), axis_gain=change("axis_gain"),
                               acquisition_gain=change("acquisition_gain"),
                               refinement_gain=change("refinement_gain"))
    return output


def analyse(histories, rows, tables):
    """Compare selected axes with fixed five-candidate searches in pp.

    The raw G1 proposal, including rejected proposals, is a fixed reference
    for all checkpoints. A failed first request supplies no axis and uses
    START. The first retained axis becomes available only on first admission.
    """
    trials._validate(rows)
    transfer._compile(histories)
    pairs = scoring._validate(tables)
    if len(rows)//2 != pairs:
        raise ValueError("The diagnostic and primary panels must have the same pairs")
    programs, seeds, slots, counts = _design(histories)
    result = {metric: {f"{c}-{a}": [[] for _ in GENERATIONS]
                       for c in transfer.CHAINS for a in ARMS} for metric in METRICS}
    for i in range(pairs):
        a, b = (transfer._training(row["reviews"]) for row in rows[2*i:2*i+2])
        ab, seed_ab = _direction(a, b, programs, seeds)
        ba, seed_ba = _direction(b, a, programs, seeds)
        # The two test losses are in basis points. Average before converting.
        losses = {k: float((ab[k]+ba[k])/200) for k in ab}
        seed_losses = {k: float((seed_ab[k]+seed_ba[k])/200) for k in seeds}
        for (name, g), (seed, alternatives) in slots.items():
            values = {k: losses[key] for k, key in alternatives.items()}
            direct = tables["direct"][name][g][i]
            adaptation = tables["adaptation"][name][g][i]
            if (not isclose(seed_losses[seed], direct+adaptation, rel_tol=0, abs_tol=1e-10)
                    or not isclose(values["zero"], tables["direct"]["1-zero"][g][i],
                                   rel_tol=0, abs_tol=1e-10)):
                raise ValueError("Inconsistent seed, baseline or paired external scores")
            axis = values["axis"]
            values.update(seed=seed_losses[seed], direct=direct, adaptation=adaptation,
                          axis_gain=values["zero"]-axis,
                          acquisition_gain=values["zero"]-values["first"],
                          refinement_gain=values["first"]-axis,
                          axis_vs_raw=values["raw_axis"]-axis,
                          axis_vs_gate=values["gate"]-axis,
                          axis_vs_carry=values["carry"]-axis)
            for metric, value in values.items():
                result[metric][name][g].append(value)
    n = pairs*len(transfer.CHAINS)
    means = {a: {metric: [fsum(x for c in transfer.CHAINS for x in table[f"{c}-{a}"][g])/n
                          for g in GENERATIONS] for metric, table in result.items()} for a in ARMS}
    return dict(panel=dict(pairs=pairs, chains=len(transfer.CHAINS), omitted=len(rows)%2,
                           gate_axis=GATE[:], carry_axis=CARRY[:], steps=list(policy.STEPS)),
                tables=result, arms=means, availability=counts, decomposition=_decomposition(means),
                scope="Descriptive comparisons in percentage points. Axis losses use START as seed. "
                      "The raw G1 generator also has a separate original-seed reference. Missing "
                      "generators use START alone. First holds the first admitted axis fixed from "
                      "its admission onward. Gains favor the current inherited axis. The acquisition "
                      "term includes first-axis quality. These are conditional on realized paths.")
