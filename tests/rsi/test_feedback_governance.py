"""Prospective checks for the bounded Scientist gate and private rollback."""
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
import json
import sys

import pytest

from agent.scientist.evidence_lab import engine, feedback as fb

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts/evidence_lab"
sys.path.insert(0, str(SCRIPTS))
import run_feedback as run
sys.path.pop(0)


def response(prior=36, threshold=1.25):
    return {"program": dict(engine.FOUNDER, prior=prior, threshold=threshold),
            "hypothesis": "Smoothing should help.", "rationale": "Joint strata are rare.",
            "falsifier": "A later increase in loss."}


def observed(gain=0.01, se=0.002, worst_drop=0.002):
    return dict(gain=gain, se=se, worst_drop=worst_drop, previous="words", selected="field")


@pytest.mark.parametrize("gate,audit,action,why", [
    (observed(-0.01), observed(), "reject", "gate_no_gain"),
    (observed(), observed(-0.003), "rollback", "audit_no_gain"),
    (observed(), observed(0.01, 0.002, -0.00001), "rollback", "journal_sensitive"),
    (observed(), observed(0.002, 0.002), "rollback", "audit_uncertain"),
    (observed(), observed(), "accept", "replicated"),
])
def test_provisional_state_never_changes_parent(monkeypatch, gate, audit, action, why):
    measurements = iter([gate, audit])
    old = deepcopy(engine.FOUNDER)
    monkeypatch.setattr(fb, "measure", lambda *args: next(measurements))
    trial = fb.evaluate([], [], response())
    assert (trial["decision"], trial["reason"]) == (action, why)
    assert trial["provisional"] == (action != "reject")
    assert trial["active"] == (response()["program"] if action == "accept" else old)
    assert engine.FOUNDER == old


def test_nonreplication_changes_next_gate(monkeypatch):
    seq = iter([observed(), observed(-0.001), observed(0.0005), observed()])
    monkeypatch.setattr(fb, "measure", lambda *args: next(seq))
    first = fb.evaluate([], [], response())
    second = fb.evaluate([], [first], response(47, 0))
    assert first["decision"] == "rollback" and first["rule"]["gate_z"] == 0
    assert second["rule"]["gate_z"] == pytest.approx(1/3)
    assert second["rule"]["audit_z"] == pytest.approx(4/3)
    assert second["reason"] == "gate_uncertain"
    assert second["previous_rule"] == "accept"


def test_accepted_threshold_cannot_be_downgraded_by_proposer(monkeypatch):
    seq = iter([observed(), observed(), observed(0.002), observed()])
    monkeypatch.setattr(fb, "measure", lambda *args: next(seq))
    a = fb.evaluate([], [], response())
    b = fb.evaluate([], [a], response(47, 0))
    assert b["decision"] == "reject"
    assert b["active"] == a["active"] and b["rule"]["gate_z"] == 1.25


def test_journal_deletion_is_cluster_wise(monkeypatch):
    held = [engine.Article(str(i), 2017, "group", j, 10, 0, 0, 0)
            for i, j in enumerate(["x", "x", "y", "z"])]
    def fake(*args):
        return (dict(year=2017, gain=0.125, se=0.1, journals=3, n=4,
                     reference_search=dict(selected="question"), candidate_search=dict(selected="words")),
                [dict(reference=x, candidate=y) for x, y in [(0.5, 0), (0.5, 0), (0, 0), (0, 0)]])
    monkeypatch.setattr(engine, "compare", fake)
    stats = fb.measure(held, 2017, {}, {})
    assert stats["fragile_clusters"] == 1 and stats["worst_drop"] == 0


def test_future_labels_cannot_affect_any_decision():
    rows = fb.load(run.BASE, "A", "supplement", locked=True)
    history = []
    for i, (g, a) in enumerate(fb.SCHEDULE):
        alternate = [replace(r, label=1-r.label) if r.year >= g else r for r in rows]
        for arm in fb.ARMS:
            assert fb.question(rows, "supplement", history, arm) == fb.question(alternate, "supplement", history, arm)
        for label in ("visible", "masked"):
            prompt = fb.question(rows, "supplement", history, label)
            decoded = json.loads(prompt.split("Evidence:\n")[1])
            assert len(decoded["trials"]) == (i if label == "visible" else 0)
            assert decoded["active_policy"] == fb.current(history)
            assert max(map(int, decoded["profile"]["year"])) == g - 1
        step = response(45 + i)
        frozen = fb.evaluate(rows, history, step)
        later = [replace(r, label=1-r.label) if r.year > a else r for r in rows]
        assert frozen == fb.evaluate(later, history, step)
        history.append(frozen)
    with pytest.raises(ValueError):
        fb.evaluate(rows, history, response(200))


def test_shared_proposal_and_balanced_dispatch():
    slots = [run.slot(t, a, g) for g in range(1, 5) for t, a in run.jobs(g)]
    assert len(slots) == len(set(slots)) == 56
    for t in run.SERIES:
        assert run.slot(t, "visible", 1) == run.slot(t, "masked", 1)
        assert run.slot(t, "visible", 2) != run.slot(t, "masked", 2)


def test_interrupted_request_is_not_dispatched_twice(tmp_path):
    out = tmp_path / "x.json"
    def interrupt(*args, **kwargs):
        raise KeyboardInterrupt()
    with pytest.raises(KeyboardInterrupt):
        run.invoke(out, "x", "synthetic", interrupt)
    with pytest.raises(FileExistsError):
        run.invoke(out, "x", "synthetic", interrupt)


def test_invalid_or_duplicate_slot_is_charged_and_not_promoted(monkeypatch, tmp_path):
    out = tmp_path / "failure.json"
    def broken(row, *args, **kwargs):
        row.update(input_tokens=60, output_tokens=4, total_tokens=64)
        return "malformed"
    row = run.invoke(out, "failure", "synthetic", broken)
    assert run.parse(row) == (None, "invalid_response")
    assert json.loads(out.read_bytes())["total_tokens"] == 64
    monkeypatch.setattr(fb, "measure", lambda *args: observed())
    a = fb.evaluate([], [], response())
    repeated = fb.evaluate([], [a], response())
    assert repeated["decision"] == "failed" and repeated["reason"] == "repeated_policy"
    assert repeated["active"] == a["active"]
    failed = fb.evaluate([], [a, repeated], *run.parse(row))
    assert failed["active"] == a["active"] and not failed["provisional"]
