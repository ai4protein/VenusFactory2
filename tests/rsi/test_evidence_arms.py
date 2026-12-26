"""Checks for the post-hoc history control, legacy generation and follow-up criteria."""
from pathlib import Path
import json
import sys

import pytest

BASE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BASE / "scripts/evidence_lab"))
import history_control as arm
import triage
import verify_series as audit
sys.path.pop(0)


def test_gate_history_is_hidden_but_current_policy_is_inherited():
    records = json.loads((audit.BASE / "review_indexing.json").read_bytes())
    topic, rows, results = audit.replay(records)
    prompt = arm.prepare(topic, rows, results[:1])
    data = json.loads(prompt.split("Evidence:\n")[-1])
    assert data["prior_trials"] == []
    assert data["context"] == {"active_policy": results[0]["active"]}
    assert max(map(int, data["training_profile"]["year"])) == 2020
    assert results[0]["hypothesis"] not in prompt


def test_trial_control_refuses_tampered_receipt():
    records = json.loads((audit.BASE / "open_access.json").read_bytes())
    records[1]["usage"]["total_tokens"] += 1
    with pytest.raises(ValueError, match="tokens"):
        audit.replay(records)


def test_triage_never_uses_a_single_challenge():
    pooled = [{"cohort": c, "checkpoint": i, "gain": float(i), "adjacent": float(i > 0)}
              for c in ("original", "external") for i in range(4)]
    assert triage.classify(pooled)["triage"] == "follow_up"
    pooled[-1].update(gain=0, adjacent=-2)
    result = triage.classify(pooled)
    assert result["triage"] == "archive"
    assert result["strictly_increasing_point_estimates"] == {"original": True, "external": False}
    with pytest.raises(ValueError, match="Incomplete"):
        triage.classify(pooled[:-1])


def test_all_arms_replay_without_requests(monkeypatch):
    def fail(*args, **kwargs):
        pytest.fail("Model requested during replay")
    monkeypatch.setattr(audit.notebook, "_call", fail)
    audit.check_ssh_repeat()
    saved = json.loads((audit.BASE / "leads.json").read_bytes())
    assert audit.crosscheck.compare(triage.build(), saved, "triage") < 1e-15
