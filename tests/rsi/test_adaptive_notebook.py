"""Private opt-in admission, original protocol compatibility and SSH reconstruction."""
from pathlib import Path
import json

import pytest
from agent.scientist.evidence_lab import adaptive, bridge, notebook as nb

TOPIC = "review_indexing"
BASE = Path(__file__).resolve().parents[2] / "docs/rsi/evidence-lab"


@pytest.fixture
def original(monkeypatch):
    monkeypatch.delenv("VENUS_EVIDENCE_QUEUE", raising=False)
    monkeypatch.setenv("WEBUI_V2_MODE", "local")
    monkeypatch.setenv("VENUS_EVIDENCE_GOVERNOR", adaptive.VERSION)
    data = json.loads((BASE / (TOPIC + ".json")).read_bytes())
    answers = []
    for row in data:
        content = row["response"].copy()
        if row["step"] == "scientist":
            content["program"] = json.dumps(content["program"])
        answers.append(json.dumps(content))

    def fake(row, prompt, fields, *, evidence):
        assert evidence
        row.update(total_tokens=25)
        return answers.pop(0)
    monkeypatch.setattr(nb.desktop, "request", fake)
    return data


def test_active_rolls_back_and_freezes_governor_for_whole_lineage(tmp_path, monkeypatch, original):
    parent = None
    for i, step in enumerate(["agent", "scientist", "scientist", "scientist", "researcher"]):
        result = nb.execute(tmp_path, step, TOPIC, parent)
        assert result["status"] == "complete" and result["governor"] == adaptive.VERSION
        parent = result["id"]
        state = nb._read(tmp_path, parent)
        monkeypatch.delenv("VENUS_EVIDENCE_GOVERNOR", raising=False)
        if i == 2:
            previous, new = state["history"]
            assert previous["decision"] == new["previous_rule"] == "accept"
            assert new["decision"] == "rollback"
            assert new["reason"] == "audit_uncertain"
            assert new["active"] == new["parent"] == previous["active"]
            with pytest.raises(ValueError):
                nb.diagnostic(tmp_path, parent)
        if i == 3:
            assert state["history"][2]["parent"] == state["history"][0]["active"]
    assert len(state["final"]) == 4
    assert "audit uncertain" in (tmp_path / parent / "README.md").read_text(encoding="utf8")


def test_default_does_not_inherit_new_flag_after_start(tmp_path, original, monkeypatch):
    monkeypatch.delenv("VENUS_EVIDENCE_GOVERNOR")
    head = nb.execute(tmp_path, "agent", TOPIC)
    monkeypatch.setenv("VENUS_EVIDENCE_GOVERNOR", adaptive.VERSION)
    first = nb.execute(tmp_path, "scientist", TOPIC, head["id"])
    second = nb.execute(tmp_path, "scientist", TOPIC, first["id"])
    assert second["governor"] == "original" and second["decision"] == "accept"
    assert nb.diagnostic(tmp_path, second["id"])["action"] == "rollback"
    assert adaptive.select({}, "free") == "original"
    monkeypatch.setenv("VENUS_EVIDENCE_GOVERNOR", "unknown")
    with pytest.raises(ValueError):
        nb.execute(tmp_path, "agent", TOPIC)


def test_ssh_worker_checks_the_governor_and_recalculates_rollbacks(tmp_path, original, monkeypatch):
    seen = set()
    def transmit(row, prompt, fields):
        item = {"id": "3"*32, "step": row["stage"], "prompt": prompt, "until": 1}
        if row["stage"] == "scientist":
            assert "respective" in prompt and "adaptive-v1" in prompt
            tampered = dict(item, prompt=prompt.replace("adaptive-v1", "unknown"))
            with pytest.raises(ValueError):
                bridge._validate(tampered, seen)
        value = bridge._answer(item, seen)
        assert not value["receipt"].get("error")
        return value["answer"]

    monkeypatch.setenv("VENUS_EVIDENCE_QUEUE", str(tmp_path / "queue"))
    monkeypatch.setattr(bridge, "request", transmit)
    parent = None
    for step in ["agent", "scientist", "scientist", "scientist", "researcher"]:
        result = nb.execute(tmp_path, step, TOPIC, parent)
        assert result["status"] == "complete"
        parent = result["id"]
    assert len(seen) == 4
    assert nb._read(tmp_path, parent)["history"][1]["decision"] == "rollback"
