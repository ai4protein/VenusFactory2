"""Statistical invariants and an offline rehearsal of the agent-to-report workflow."""
import io
import json
import re
import statistics
import zipfile
from dataclasses import replace
from hashlib import sha256

import pytest

from agent.scientist.evidence_lab import engine as e
from agent.scientist.evidence_lab import notebook as nb
from agent.scientist.evidence_lab import prompts
from agent.scientist.literature_fallback import desktop

TOPIC = "review_indexing"
PROGRAM = {**e.FOUNDER, "partitions": ["field+words", "colon", "question", "words"], "prior": 35}


def reply(fields, index=0):
    result = {field: "Illustrative test response." for field in fields}
    if "program" in fields:
        result["program"] = json.dumps({**PROGRAM, "prior": 35 + index})
    return json.dumps(result)


@pytest.fixture()
def scripted(monkeypatch):
    calls = []

    def fake(row, prompt, fields, *, evidence):
        assert evidence
        calls.append(prompt)
        row.update(total_tokens=42, input_tokens=40, output_tokens=2)
        return reply(fields, len(calls))

    monkeypatch.setattr(desktop, "request", fake)
    return calls


@pytest.mark.parametrize("topic", e.TOPICS)
def test_snapshot_is_complete(topic):
    rows, source = e.load(topic)
    assert len(rows) == 2700
    assert len(set(r.id for r in rows)) == len(rows)
    assert all(re.fullmatch(r"MED/[0-9]+", r.id) for r in rows)
    assert all(0 < sum(r.label for r in rows if r.year == year) < 300 for year in range(2017, 2026))
    assert source["sha256"] == sha256((e.DATA / "records.csv").read_bytes()).hexdigest()


def test_fail_closed_on_changed_observations(tmp_path):
    (tmp_path / "records.csv").write_bytes(b"changed")
    (tmp_path / "provenance.json").write_text('{"sha256":"unmatched"}')
    with pytest.raises(ValueError, match="checksum"):
        e.load(TOPIC, tmp_path)


@pytest.mark.parametrize("key,bad", [
    ("risk", -1), ("risk", float("inf")), ("risk", float("nan")), ("prior", False),
    ("threshold", 2.01), ("quantile", 0.98), ("new", 0.2),
    ("partitions", ["field", "year", "journal", "open_access"]),
    ("partitions", ["words", "colon", "field+words", "words+field"]),
    ("partitions", ["field", "words", "colon", "question+question"]),
    ("partitions", ["words", "label", "colon", "question"]),
    ("partitions", ["words", "field", "question", "import os"]),
    ("partitions", ["words", "colon", "question"]),
])
def test_invalid_programs(key, bad):
    with pytest.raises(ValueError):
        e.policy({**PROGRAM, key: bad})


@pytest.mark.parametrize("gate,audit,threshold,decision", [
    (-.01, .7, 0, "reject"), (.001, .02, 1, "reject"), (.01, .02, 1, "reject"),
    (.01, -.1, 0, "reverse"), (.01, 0, 0, "reverse"), (.01, .02, 0, "accept"),
])
def test_decision_boundaries(gate, audit, threshold, decision):
    assert e.decide({"gain": gate, "se": .01}, {"gain": audit}, threshold) == decision


def test_replay_and_label_isolation():
    rows, _ = e.load(TOPIC)
    scrambled = [replace(r, label=1-r.label) if r.year >= 2019 else r for r in rows]
    traces = []
    for sample in (rows, scrambled):
        stats, predictions = e.compare(sample, 2019, e.FOUNDER, PROGRAM)
        assert len(predictions) == stats["n"] == 300
        losses = [(r["candidate"] - r["label"])**2 for r in predictions]
        assert statistics.fmean(losses) == stats["candidate_loss"]
        traces.append([stats["candidate_search"], [r["candidate"] for r in predictions]])
        assert len(stats["candidate_search"]["trials"]) == len(stats["reference_search"]["trials"]) == 4
    assert traces[0] == traces[1]
    altered_final = [replace(r, label=1-r.label) if r.year == 2025 else r for r in rows]
    history = []
    for g in range(3):
        candidate = {**PROGRAM, "risk": 0.5 + g}
        result, scores = e.evaluate(rows, history, candidate)
        assert e.evaluate(altered_final, history, candidate) == (result, scores)
        history.append(result)
    challenge, predictions = e.challenge(rows, history)
    assert len(challenge) == len(predictions) == 4
    assert challenge[0]["gain"] == 0
    with pytest.raises(ValueError):
        e.challenge(rows, history[:-1])


def test_journal_standard_error():
    rows, _ = e.load(TOPIC)
    with pytest.raises(ValueError):
        e.estimate([rows[0], rows[0]], [.5, -.5])
    pair = [rows[0], replace(rows[0], journal="other")]
    result = e.estimate(pair, [.1, .3])
    assert result["gain"] == pytest.approx(.2)
    assert result["se"] == pytest.approx(.1)


def test_busy_or_invalid_requests_keep_quota(tmp_path):
    calls = []
    opts = dict(complete=lambda *_: "", model="free", admit=lambda: calls.append(1))
    with nb._exclusive(tmp_path):
        with pytest.raises(RuntimeError):
            nb.execute(tmp_path, "agent", TOPIC, **opts)
    with pytest.raises(FileNotFoundError):
        nb.execute(tmp_path, "researcher", TOPIC, "b"*32, **opts)
    assert not calls
    result = nb.execute(tmp_path, "agent", TOPIC, **opts)
    assert result["status"] == "failed" and calls == [1]


def test_generation_of_older_records_is_projected_without_mutating_files(tmp_path, scripted):
    completed = nb.execute(tmp_path, "scientist", TOPIC)
    path = tmp_path / completed["id"] / "run.json"
    original = json.loads(path.read_bytes())
    del original["generation"]
    path.write_text(json.dumps(original))
    assert nb.list_runs(tmp_path)[0]["generation"] == 1
    assert json.loads(path.read_bytes()) == original


def test_series_and_bundle(scripted, tmp_path):
    parent = None
    ids = []
    for i, step in enumerate(["agent", "scientist", "scientist", "scientist", "researcher"]):
        run = nb.execute(tmp_path, step, TOPIC, parent)
        assert run["status"] == "complete" and run["total_tokens"] == 42
        assert run["generation"] == min(3, i)
        assert "2025" not in scripted[-1] if i < 4 else "2025" in scripted[-1]
        assert len(json.loads(scripted[-1].split("Evidence:\n")[-1])["prior_trials"]) == max(0, i-1)
        parent = run["id"]
        ids.append(parent)
    assert len(nb.list_runs(tmp_path)) == 5
    record = nb._read(tmp_path, parent)
    assert len(record["history"]) == 3 and len(record["final"]) == 4
    extra = nb.execute(tmp_path, "agent", TOPIC)
    (tmp_path / parent / "unrelated.txt").write_text("private")
    with zipfile.ZipFile(io.BytesIO(nb.bundle(tmp_path, parent))) as z:
        assert "README.md" in z.namelist()
        assert len(z.read("sources.csv").splitlines()) == 2701
        assert "unrelated.txt" not in z.namelist()
        assert all(extra["id"] not in name for name in z.namelist())
        for name, digest in json.loads(z.read("manifest.json")).items():
            assert sha256(z.read(name)).hexdigest() == digest
        assert sum(n.endswith("usage.json") for n in z.namelist()) == 5
    for parent_id in (parent, ids[-2]):
        with pytest.raises(ValueError):
            nb.execute(tmp_path, "scientist", TOPIC, parent_id)
    with pytest.raises(ValueError):
        nb.execute(tmp_path, "researcher", "open_access", ids[0])
    with pytest.raises(ValueError):
        nb.bundle(tmp_path, "../other")


def test_failed_attempts_preserve_evidence_and_auth(scripted, tmp_path, monkeypatch):
    agent = nb.execute(tmp_path, "agent", TOPIC)
    for error in ["unexpected_tool", "desktop_unavailable", "timeout"]:
        def bad(row, *args, **kwargs):
            row.update(error=error)
        monkeypatch.setattr(desktop, "request", bad)
        failed = nb.execute(tmp_path, "scientist", TOPIC, agent["id"])
        assert (failed["status"], failed["error"], failed["total_tokens"]) == ("failed", error, None)
        assert (tmp_path / failed["id"] / "usage.json").is_file()
        with pytest.raises(ValueError):
            nb.execute(tmp_path, "researcher", TOPIC, failed["id"])
    assert len(nb.list_runs(tmp_path)) == 4


def test_free_cannot_start_scientist_or_inherit_desktop(scripted, tmp_path):
    def free(prompt, fields, row):
        return reply(fields)

    agent = nb.execute(tmp_path, "agent", TOPIC, complete=free, model="fixture")
    assert agent["route"] == "free"
    with pytest.raises(ValueError):
        nb.execute(tmp_path, "scientist", TOPIC, agent["id"], complete=free, model="fixture")
    with pytest.raises(ValueError):
        nb.execute(tmp_path, "scientist", TOPIC, agent["id"])
    assert not scripted


def test_stale_recovery_does_not_kill_live_run(tmp_path, scripted):
    record = nb.execute(tmp_path, "agent", TOPIC)
    record["status"] = "running"
    nb._store(tmp_path / record["id"] / "run.json", record)
    with nb._exclusive(tmp_path):
        assert nb.list_runs(tmp_path)[0]["status"] == "running"
        with pytest.raises(RuntimeError):
            nb.execute(tmp_path, "agent", TOPIC)
    assert nb.list_runs(tmp_path)[0]["error"] == "interrupted"


@pytest.mark.parametrize("raw", ["null", "{}", '{"a":1,"a":2}', "no code", "x"*8001,
                                  '{"observation":"<b>Hi</b>","question":"Q","caution":"C"}'])
def test_malformed_agent_answer(raw):
    with pytest.raises(ValueError):
        prompts.parse("agent", raw)


def test_retry_notice_is_not_a_tool_or_model_change():
    events = [
        {"type": "error", "message": "Reconnecting... 1/5"},
        {"type": "item.completed", "item": {"type": "error", "severity": "warning",
                                             "message": "Falling back from WebSockets to HTTPS transport."}},
        {"type": "item.completed", "item": {"type": "agent_message", "text": "yes"}},
        {"type": "turn.completed", "usage": {"input_tokens": 100, "cached_input_tokens": 80,
                                              "output_tokens": 10, "reasoning_output_tokens": 8}},
    ]
    row = {"exit": 0}
    lines = [json.dumps(r).encode() for r in events]
    assert desktop._events(row, desktop._transport_notices(row, lines)) == "yes"
    assert row["total_tokens"] == 110 and row["https_retry"] and row["reconnections"] == 1
    assert "error" not in row
    lines.insert(0, b'{"type":"item.started","item":{"type":"command_execution"}}')
    desktop._events(row, desktop._transport_notices(row, lines))
    assert row["error"] == "unexpected_tool"
