"""Private three-round learning, offline SSH replay and year isolation."""
from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path

import pytest

from agent.scientist.evidence_lab import adaptive, bridge, credit, engine, notebook as nb

ARCHIVE = Path(__file__).resolve().parents[2] / "docs/rsi/evidence-lab"


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setenv("WEBUI_V2_MODE", "local")
    monkeypatch.setenv("VENUS_EVIDENCE_GOVERNOR", credit.VERSION)
    monkeypatch.delenv("VENUS_EVIDENCE_QUEUE", raising=False)
    monkeypatch.setattr(nb.desktop, "request", lambda *a, **k: pytest.fail("Unexpected model request"))


def proposal(i):
    return {**engine.FOUNDER, "prior": 40 + i, "partitions": ["words+field", "colon", "question", "field"]}


def build_history(rows, n):
    history = []
    for i in range(1, n + 1):
        entry, _ = adaptive.evaluate(rows, history, proposal(i), credit.VERSION)
        entry["hypothesis"] = f"Simulated trial {i}."
        history.append(entry)
    return history


def test_only_the_first_outcome_is_mature_at_the_third_gate(monkeypatch):
    rows, _ = engine.load("open_access")
    history = build_history(rows, 2)
    for entry in history:
        assert entry["learning"]["released"] == []
        assert entry["learning"]["state"] == credit.initial()
    assert history[0]["decision"] == "reject"
    saved = deepcopy(history)
    compare = engine.compare
    observed = []

    def watch(sample, year, reference, candidate):
        observed.append(year)
        assert max(r.year for r in sample) == year == 2021
        assert reference == history[0]["parent"]
        assert candidate == history[0]["proposed"]
        return compare(sample, year, reference, candidate)

    monkeypatch.setattr(engine, "compare", watch)
    assert adaptive.learning_context(rows, history[:1])["released"] == []
    assert observed == []
    learning = adaptive.learning_context(rows, history)
    assert observed == [2021]
    [outcome] = learning["released"]
    assert outcome["generation"] == 1 and outcome["label"] == "false_reject"
    assert learning["state"]["gate"][0] > 0
    assert learning["state"]["audit"] == credit.initial()["audit"]
    # No outcome from G2, G3 or the common holdout can enter the update.
    changed = [replace(r, label=1 - r.label) if r.year > 2021 else r for r in rows]
    assert adaptive.learning_context(changed, history) == learning
    assert history == saved
    monkeypatch.setattr(engine, "compare", compare)
    trial, _ = adaptive.evaluate(rows, history, proposal(3), credit.VERSION)
    assert trial["learning"]["gate_offset"] > 0
    assert trial["learning"]["audit_offset"] == 0
    assert trial["decision"] == credit.decide(learning["state"], trial["parent"], trial["gate"], trial["audit"])
    assert history == saved
    with pytest.raises(ValueError, match="remaining"):
        adaptive.learning_context(rows, [*history, trial])
    invalid = deepcopy(history)
    invalid[0]["audit"]["year"] = 2019
    with pytest.raises(ValueError, match="history"):
        adaptive.learning_context(rows, invalid)


def test_holdout_cannot_change_decisions_or_scientist_prompts():
    rows, _ = engine.load("open_access")
    changed = [replace(r, label=1 - r.label) if r.year == engine.FINAL_YEAR else r for r in rows]
    history = build_history(rows, 3)
    assert build_history(changed, 3) == history
    run = {"step": "scientist", "topic": "open_access", "governor": credit.VERSION}
    for index in range(3):
        parent = {"history": history[:index]}
        prompt, _, results, evidence = nb._prepare(rows, run, parent)
        assert not results and not evidence
        assert prompt == nb._prepare(changed, run, parent)[0]
        payload = json.loads(prompt.split("\nEvidence:\n")[1])
        assert "final_scores" not in payload["context"]
        assert len(payload["context"]["learning"]["released"]) == int(index == 2)
        assert max(map(int, payload["training_profile"]["year"])) < engine.SCHEDULE[index][0]


@pytest.mark.parametrize("topic", engine.TOPICS)
def test_original_prompt_hashes_and_default_stay_unchanged(topic, tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "scripts/evidence_lab"))
    from verify_series import verify_prompt

    archive = json.loads((ARCHIVE / f"{topic}.json").read_bytes())
    frozen = json.loads((ARCHIVE / "prompts.json").read_bytes())
    answers = iter(archive)
    monkeypatch.delenv("VENUS_EVIDENCE_GOVERNOR")

    def fake(row, prompt, fields, *, evidence):
        record = next(answers)
        assert evidence and row["stage"] == record["step"]
        digest = record["usage"]["prompt_sha256"]
        assert sha256(frozen[digest].encode()).hexdigest() == digest
        # The archive verifier allows sub-1e-15 differences only in recomputed
        # gain/loss statistics. Instructions, policy and evidence must match.
        verify_prompt(prompt, record["usage"])
        content = record["response"].copy()
        if "program" in content:
            content["program"] = json.dumps(content["program"])
        return json.dumps(content)

    monkeypatch.setattr(nb.desktop, "request", fake)
    parent = None
    for record in archive:
        result = nb.execute(tmp_path, record["step"], topic, parent)
        assert result["governor"] == adaptive.ORIGINAL and result["status"] == "complete"
        parent = result["id"]
        monkeypatch.setenv("VENUS_EVIDENCE_GOVERNOR", credit.VERSION)
    assert adaptive.select({}, "free") == adaptive.ORIGINAL
    assert adaptive.select({}, "desktop") == credit.VERSION
    assert adaptive.select({"governor": adaptive.VERSION}, "desktop") == adaptive.VERSION


def test_ssh_reconstructs_released_evidence_and_rejects_tampering(tmp_path, monkeypatch):
    seen = set()
    prompts = []
    calls = []

    def fake(row, prompt, fields, *, evidence):
        assert evidence
        calls.append(prompt)
        answer = {key: "Synthetic publication index observation." for key in fields}
        if "program" in answer:
            answer["program"] = json.dumps(proposal(len(calls) - 1))
        return json.dumps(answer)

    def transfer(row, prompt, fields):
        prompts.append(prompt)
        item = {"id": "7" * 32, "step": row["stage"], "prompt": prompt, "until": 1}
        if len(prompts) == 4:
            prefix, raw = prompt.split("\nEvidence:\n")
            for key in ("state", "released", "governor"):
                payload = json.loads(raw)
                if key == "governor":
                    payload["context"][key] = adaptive.VERSION
                elif key == "released":
                    payload["context"]["learning"][key][0]["year"] = 2025
                else:
                    payload["context"]["learning"][key]["gate"][0] += 0.1
                changed = prefix + "\nEvidence:\n" + json.dumps(payload, sort_keys=True, separators=(",", ":"))
                assert bridge._answer(dict(item, prompt=changed), seen)["answer"] is None
        result = bridge._answer(item, seen)
        assert result["answer"] and not result["receipt"].get("error")
        return result["answer"]

    monkeypatch.setattr(nb.desktop, "request", fake)
    monkeypatch.setattr(bridge, "request", transfer)
    monkeypatch.setenv("VENUS_EVIDENCE_QUEUE", str(tmp_path / "simulated"))
    parent = None
    originals = {}
    for i, stage in enumerate(("agent", "scientist", "scientist", "scientist", "researcher")):
        result = nb.execute(tmp_path, stage, "open_access", parent)
        assert result["status"] == "complete" and result["governor"] == credit.VERSION
        parent = result["id"]
        monkeypatch.setenv("VENUS_EVIDENCE_GOVERNOR", adaptive.ORIGINAL)
        originals[parent] = (tmp_path / parent / "run.json").read_bytes()
        if i < 3:
            assert "feedback_label" not in result
        if i == 3:
            assert result["feedback_year"] == 2021 and result["feedback_label"] == "false_reject"
            with pytest.raises(ValueError):
                nb.diagnostic(tmp_path, parent)
    assert calls == prompts and len(calls) == 5
    assert len(seen) == 4
    assert all((tmp_path / k / "run.json").read_bytes() == v for k, v in originals.items())
    report = nb._read(tmp_path, parent)
    assert len(report["final"]) == 4
    assert "G1 follow-up in 2021" in (tmp_path / parent / "README.md").read_text(encoding="utf8")
    assert "learning" not in json.loads(prompts[-1].split("\nEvidence:\n")[1])["context"]
