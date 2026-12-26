"""Online admission for bibliographic searches with delayed, paired feedback."""
from __future__ import annotations

import math

from . import feedback

VERSION = "learning-v1"
FLOOR = feedback.FLOOR
RATE = 0.5
LIMIT = 0.35


def initial():
    """Each stage stores a shared offset and one offset per partition-change flag."""
    return {"gate": [0.0, 0.0, 0.0], "audit": [0.0, 0.0, 0.0]}


def signal(result):
    gain, se = result["gain"], result["se"]
    if not math.isfinite(gain) or not math.isfinite(se) or se < 0:
        raise ValueError("Invalid paired effect")
    return 0.0 if abs(gain) <= FLOOR else gain / (abs(gain) + se + FLOOR)


def changed(result):
    if "previous" in result:
        return result["previous"] != result["selected"]
    return result["reference_search"]["selected"] != result["candidate_search"]["selected"]


def _clip(value):
    if not math.isfinite(value):
        raise ValueError("Non-finite offset")
    return max(-LIMIT, min(LIMIT, value))


def correction(state, stage, result):
    w = state[stage]
    return _clip(w[0] + w[1 + int(changed(result))])


def decide(state, parent, gate, audit):
    """Only prior feedback may enter state. Treat a provisional change as private."""
    threshold = parent["threshold"]
    if not 0 <= threshold <= 2:
        raise ValueError("Invalid inherited threshold")
    g = signal(gate) - threshold / (1 + threshold) + correction(state, "gate", gate)
    a = signal(audit) + correction(state, "audit", audit)
    if g <= 0:
        return "reject"
    if a <= 0 or max(gate["gain"], audit["gain"]) <= FLOOR:
        return "rollback"
    return "accept"


def classify(action, outcome):
    """Operational hindsight labels, conditional on the next cohort only."""
    if action == "failed":
        return "failed"
    if action not in ("accept", "reject", "rollback"):
        raise ValueError("Unknown action")
    x = signal(outcome)
    if x == 0:
        return "tie"
    if action == "accept":
        return "false_accept" if x < 0 else "correct"
    if x < 0:
        return "correct"
    return "false_reject" if action == "reject" else "false_rollback"


def update(state, trials, *, before):
    """Apply a batch once, after its feedback year and before the next gate.

    Failed calls carry no label. Each valid slot shares the batch weight, including
    ties and correct decisions. Never alter a previously recorded state.
    """
    increments = {key: [[], [], []] for key in ("gate", "audit")}
    valid = 0
    for trial in trials:
        if trial["decision"] == "failed":
            continue
        gate, audit, outcome = (trial[key] for key in ("gate", "audit", "feedback"))
        if not (gate["year"] < audit["year"] < outcome["year"] < before):
            raise ValueError("Feedback has not matured")
        valid += 1
        mistake = classify(trial["decision"], outcome)
        stages = {"false_accept": ("gate", "audit"), "false_reject": ("gate",),
                  "false_rollback": ("audit",)}.get(mistake, ())
        for stage in stages:
            change = RATE * signal(outcome) / (2 * len(stages))
            increments[stage][0].append(change)
            increments[stage][1 + int(changed(trial[stage]))].append(change)
    return {stage: [_clip(w + math.fsum(values) / max(1, valid))
                    for w, values in zip(state[stage], delta, strict=True)]
            for stage, delta in increments.items()}
