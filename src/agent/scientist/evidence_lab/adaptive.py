"""Optional adaptive admission for new private notebook lineages."""
from __future__ import annotations

from collections import Counter
import math
import os

from . import engine, feedback

VERSION = "adaptive-v1"
ORIGINAL = "original"


def select(parent, route):
    if route != "desktop":
        return ORIGINAL
    # Never switch the criterion of an existing notebook midway.
    mode = parent.get("governor", ORIGINAL) if parent else os.getenv("VENUS_EVIDENCE_GOVERNOR", ORIGINAL)
    if mode not in (ORIGINAL, VERSION):
        raise ValueError("Unknown Scientist governor")
    return mode


def describe(prompt, stage):
    if stage != "scientist":
        return prompt
    marker = "The current gate requires"
    start, sep, tail = prompt.partition(marker)
    if not sep or "\nEvidence:\n" not in tail:
        raise ValueError("Incompatible Scientist template")
    data = tail.split("\nEvidence:\n", 1)[1]
    return start + """The current gate and audit require positive paired gains exceeding their respective
multiples of the journal-clustered standard error. These multiples are given in the context.
An audit gain that fails after removing any single journal also triggers rollback.
The current candidate cannot lower its own margins. Use recorded rejections and rollbacks
when revising the search. A change of winner alone does not establish degradation.
Evidence:
""" + data


def choose(gate, audit, rule):
    if not feedback.admission(gate, rule):
        return "reject", "gate_no_gain" if gate["gain"] <= feedback.FLOOR else "gate_uncertain"
    reason = feedback.audit_reason(audit, rule)
    return ("accept" if reason == "replicated" else "rollback"), reason


def evaluate(rows, history, spec, mode):
    result, predictions = engine.evaluate(rows, history, spec)
    if mode == ORIGINAL:
        return result, predictions
    if mode != VERSION:
        raise ValueError("Unknown governor")
    # Reuse the already paired predictions. Do not search again after the audit.
    rule = feedback.margins(history)
    audit = result["audit"]
    counts, sums = Counter(), Counter()
    held = [r for r in rows if r.year == audit["year"]]
    for r, pair in zip(held, predictions["audit"], strict=True):
        if r.id != pair["id"]:
            raise ValueError("Unpaired audit record")
        counts[r.journal] += 1
        sums[r.journal] += (engine.squared(pair["reference"] - r.label)
                            - engine.squared(pair["candidate"] - r.label))
    total = math.fsum(sums.values())
    audit["worst_drop"] = min((total - s) / (len(held) - counts[j]) for j, s in sums.items())
    action, reason = choose(result["gate"], audit, rule)
    result.update(previous_rule=result["decision"], rule=rule, reason=reason, decision=action,
                  active=result["proposed"] if action == "accept" else result["parent"])
    return result, predictions
