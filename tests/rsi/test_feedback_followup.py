from collections import Counter
import csv
import io
import json

import pytest

from scripts.evidence_lab import followup, original, run_feedback as run


def test_counterbalanced_order_and_prompt():
    names = []
    for g in range(1, 5):
        jobs = list(original.jobs(g))
        assert len(jobs) == (4 if g == 1 else 8)
        if g > 1:
            assert Counter(a for t, a in jobs[::2]) == {"masked": 2, "visible": 2}
        names.extend(run.slot(t, a, g) for t, a in jobs)
    assert len(names) == len(set(names)) == 28
    rows = run.fb.load(run.BASE, "B", "references")
    original_text = original.question(rows, "references", [], "visible")
    assert "uncertainty margin" not in original_text
    assert "audit gain is nonpositive" in original_text
    assert original_text == original.question(rows, "references", [], "masked")
    assert original_text != run.fb.question(rows, "references", [], "masked")


@pytest.mark.parametrize("old,action", [("accept", "accept"), ("reject", "reject"), ("reverse", "rollback")])
def test_original_transition_preserves_actual_parent_and_separates_shadow(monkeypatch, old, action):
    current, new = {"threshold": .25}, {"threshold": .1}
    def fake(*args):
        return dict(parent=current, proposed=new, gate={"gain": .001}, previous_rule=old,
                    decision="rollback", active=current)
    monkeypatch.setattr(original.fb, "evaluate", fake)
    result = original.evaluate([], [], None, None)
    assert result["shadow_adaptive"] == "rollback" and result["decision"] == action
    assert result["provisional"] is (old != "reject")
    assert result["active"] is (new if old == "accept" else current)
    assert result["rule"] == {"gate_z": .25, "audit_z": 0}


def test_failed_attempt_does_not_propagate():
    rows = run.fb.load(run.BASE, "B", "references")
    h = original.evaluate(rows, [], None, "timeout")
    assert h["decision"] == "failed" and h["reason"] == "timeout"
    assert h["active"] == h["parent"]
    assert "timeout" in original.question(rows, "references", [h], "visible")
    assert "timeout" not in original.question(rows, "references", [h], "masked")


def test_reserve_record_overlap_even_when_rehashed(tmp_path):
    directory = run.BASE / "reserve"
    raw = (directory / "records.csv").read_bytes()
    data = {(p, e): run.fb.load(run.BASE, p, e, locked=True)
            for p in run.fb.PANELS for e in run.fb.ENDPOINTS}
    held = followup.reserve(data, directory)
    for key, items in held.items():
        assert items[:3000] == data[key][:3000] and len(items) == 3150
    row = raw.splitlines()[1].split(b",")[0]
    altered = raw.replace(row + b",", next(iter(data.values()))[0].id.encode() + b",", 1)
    (tmp_path / "records.csv").write_bytes(altered)
    (tmp_path / "provenance.json").write_text(json.dumps({"sha256": run.sha(altered)}))
    with pytest.raises(ValueError, match="Repeated reserve"):
        followup.reserve(data, tmp_path)


def test_separate_frozen_followup_and_held_out_replay():
    outputs = followup.tables()
    for path, value in outputs.items():
        assert value == path.read_text(encoding="utf8")
        if "contrasts" in path.name:
            rows = list(csv.DictReader(io.StringIO(value)))
            n = 300 if path.parent.name == "reserve" else 600
            assert {int(r["n"]) for r in rows if r["section"] == "all"} == {n}
            assert all(float(r["active_difference"]) == 0 for r in rows if r["checkpoint"] == "1")
        if path.name == "decisions.csv":
            assert len(list(csv.DictReader(io.StringIO(value)))) == 28
    budget = json.loads(outputs[original.BASE / "accounting.json"])
    assert [budget[k]["calls"] for k in ("shared", "visible", "masked", "all")] == [4, 12, 12, 28]
