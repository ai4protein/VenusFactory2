"""Prespecified size of the exploratory rerun using the original Scientist rule."""
from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from agent.scientist.evidence_lab import feedback as fb

BASE = ROOT / "docs/rsi/feedback-study/original"
SERIES = [(p, e, 1) for p in fb.PANELS for e in fb.ENDPOINTS]


def jobs(generation):
    for i, task in enumerate(SERIES):
        arms = fb.ARMS if (i + generation) % 2 == 0 else fb.ARMS[::-1]
        for arm in arms[:1 if generation == 1 else 2]:
            yield task, arm


def question(rows, endpoint, history, arm):
    prompt = fb.question(rows, endpoint, history, arm)
    before, start, rest = prompt.partition("and an adaptive\nuncertainty margin.")
    _, end, after = rest.partition("Predictions are refitted")
    if not start or not end:
        raise ValueError("Unexpected protocol instructions")
    return before + """times the paired standard error. The gate gain must also be positive.
A provisional update is rolled back if the next-year audit gain is nonpositive.
The smallest gain after dropping a journal is reported for context only.
""" + end + after


def evaluate(rows, history, response, error):
    h = fb.evaluate(rows, history, response, error)
    h["shadow_adaptive"] = h["decision"]
    h["rule"] = {"gate_z": h["parent"]["threshold"], "audit_z": 0.0}
    if h["decision"] == "failed":
        return h
    action = h["previous_rule"]
    h["decision"] = "rollback" if action == "reverse" else action
    h["active"] = h["proposed"] if action == "accept" else h["parent"]
    h["provisional"] = action != "reject"
    h["reason"] = {"reject": "gate_no_gain" if h["gate"]["gain"] <= fb.FLOOR else "gate_uncertain",
                   "reverse": "audit_no_gain", "accept": "replicated"}[action]
    return h
