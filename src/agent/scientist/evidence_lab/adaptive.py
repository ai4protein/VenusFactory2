"""Optional adaptive admission for new private notebook lineages."""
from __future__ import annotations

from collections import Counter
import math
import os

from . import credit, engine, feedback

VERSION = "adaptive-v1"
ORIGINAL = "original"
GOVERNORS = (ORIGINAL, VERSION, credit.VERSION)


def select(parent, route):
    if route != "desktop":
        return ORIGINAL
    # Never switch the criterion of an existing notebook midway.
    mode = parent.get("governor", ORIGINAL) if parent else os.getenv("VENUS_EVIDENCE_GOVERNOR", ORIGINAL)
    if mode not in GOVERNORS:
        raise ValueError("Unknown Scientist governor")
    return mode


def describe(prompt, stage, mode=VERSION):
    if stage != "scientist":
        return prompt
    marker = "The current gate requires"
    start, sep, tail = prompt.partition(marker)
    if not sep or "\nEvidence:\n" not in tail:
        raise ValueError("Incompatible Scientist template")
    data = tail.split("\nEvidence:\n", 1)[1]
    if mode == credit.VERSION:
        return start + """The gate and audit use signed gains divided by absolute gain plus the journal-clustered
standard error and a small numerical floor. The gate also subtracts the inherited
threshold divided by one plus that threshold. Each stage adds a bounded adjustment
based on whether the selected partition differs from the parent's. Both scores must
be positive, and at least one stage must show positive gain, to retain a proposal.
Delayed feedback compares an earlier proposal with its own parent in the year after
its audit. It becomes available only after that year has passed. Use the released
observations to reconsider earlier mistakes. They do not establish long-term gains.
Evidence:
""" + data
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


def learning_context(rows, history):
    """Rebuild the pre-gate state, independent of any stored offsets or later labels."""
    if len(history) >= len(engine.SCHEDULE):
        raise ValueError("No remaining Scientist gate")
    before = engine.SCHEDULE[len(history)][0]
    state = credit.initial()
    released = []
    for index, trial in enumerate(history):
        gate, audit = engine.SCHEDULE[index]
        if (trial["generation"] != index + 1 or trial["gate"]["year"] != gate
                or trial["audit"]["year"] != audit):
            raise ValueError("Incompatible learning history")
        year = audit + 1
        # The next gate is also the first possible feedback year. It must
        # finish before that outcome can influence a later proposal or test.
        if year >= min(before, engine.FINAL_YEAR) or trial["decision"] == "failed":
            continue
        summary, _ = engine.compare([r for r in rows if r.year <= year], year,
                                    trial["parent"], trial["proposed"])
        result = {k: summary[k] for k in ("year", "n", "gain", "se")}
        state = credit.update(state, [{**trial, "feedback": result}], before=before)
        released.append({**result, "generation": index + 1,
                         "label": credit.classify(trial["decision"], result)})
    return {"state": state, "released": released}


def evaluate(rows, history, spec, mode, *, learning=None):
    result, predictions = engine.evaluate(rows, history, spec)
    if mode == ORIGINAL:
        return result, predictions
    if mode == credit.VERSION:
        if learning is None:
            learning = learning_context(rows, history)
        state = learning["state"]
        gate, audit = result["gate"], result["audit"]
        action = credit.decide(state, result["parent"], gate, audit)
        if action == "rollback":
            reason = "credit_gain" if max(gate["gain"], audit["gain"]) <= credit.FLOOR else "credit_audit"
        else:
            reason = "credit_gate" if action == "reject" else "credit_passed"
        result.update(previous_rule=result["decision"], reason=reason, decision=action,
                      active=result["proposed"] if action == "accept" else result["parent"],
                      learning={**learning, "gate_offset": credit.correction(state, "gate", gate),
                                "audit_offset": credit.correction(state, "audit", audit)})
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
