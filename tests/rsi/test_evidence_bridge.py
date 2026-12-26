"""Local-only SSH transport tests. Never start a real SSH or Codex process."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
import re
import stat
import sys
import time
from types import SimpleNamespace

import pytest

from agent.scientist.evidence_lab import bridge as b, engine, notebook, prompts


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(b.desktop, "request", lambda *a, **k: pytest.fail("Unexpected desktop call"))
    monkeypatch.setattr(b, "_QUEUE_SECONDS", 30)
    monkeypatch.setattr(b, "_CALL_SECONDS", 20)
    monkeypatch.setenv("VENUS_EVIDENCE_DESKTOP", "1")
    monkeypatch.setenv("WEBUI_V2_MODE", "local")
    monkeypatch.delenv("VENUS_EVIDENCE_QUEUE", raising=False)


@pytest.fixture
def scripted(monkeypatch):
    calls = []

    def complete(row, text, fields, *, evidence):
        assert evidence and text.startswith(prompts.BASE)
        calls.append(text)
        row.update(input_tokens=17, output_tokens=4, private_log="not-for-export")
        obj = {field: "Illustrative indexing evidence." for field in fields}
        if "program" in obj:
            obj["program"] = json.dumps({**engine.FOUNDER, "prior": 30 + len(calls)})
        return json.dumps(obj)

    monkeypatch.setattr(b.desktop, "request", complete)
    return calls


def packet(step="agent", topic="review_indexing", parent=None):
    rows, _ = engine.load(topic)
    text, *_ = notebook._prepare(rows, {"step": step, "topic": topic}, parent or {})
    return {"step": step, "id": "e" * 32, "prompt": text, "until": time.time() + b._QUEUE_SECONDS}


def options(**changes):
    defaults = dict(host="hl_gpu", repo="/tmp/run/qa", queue="/tmp/run/queue",
                    python="/home/user/envs/agent/bin/python", wait=1, receipts=None)
    return SimpleNamespace(**{**defaults, **changes})


def test_ssh_operands_and_strict_host_key():
    command = b._command(options())
    assert command[0] == "ssh" and command[-2] == "hl_gpu"
    assert "-oStrictHostKeyChecking=yes" in command and "-oForwardAgent=no" in command
    assert "/home/user/envs/agent/bin/python -B -u" in command[-1]
    assert "PYTHONPATH=src python3" in b._command(options(python="python3"))[-1]


@pytest.mark.parametrize("change", [
    {"host": "-option"}, {"host": "example\nhostname"}, {"repo": "relative/path"},
    {"repo": "/tmp/bad; pwd"}, {"queue": "/tmp/../root"}, {"python": "/bad/$(echo hi)"},
    {"wait": "1; echo hi"},
])
def test_ssh_rejects_ambiguous_operands(change):
    with pytest.raises(ValueError):
        b._command(options(**change))


def test_block_untrusted_jobs_before_desktop():
    job = packet()
    altered = [
        {"prompt": "unrelated task"}, {"prompt": job["prompt"] + " "},
        {"prompt": job["prompt"].replace("overall", "changed")},
        {"prompt": "X" * 35000}, {"step": "other"}, {"executable": "sh"},
        {"step": "scientist"}, {"until": 0},
    ]
    for change in altered:
        reply = b._answer({**job, **change}, set())
        assert reply["answer"] is None and reply["receipt"]["error"] == "invalid_completion"
    parent = {"step": "agent", "answer": {"question": "An unrecognized question."}}
    assert b._answer(packet("scientist", parent=parent), set())["answer"] is None
    with pytest.raises(ValueError):
        b._parse(b'{"key":1,"key":2}\n')
    with pytest.raises(ValueError):
        b._line({"id": "a" * 65536})


def test_worker_recomputes_trials_and_recognizes_only_previous_prose(tmp_path, scripted):
    journal = tmp_path / "receipts"
    receipts = set()
    result = b._answer(packet(), receipts, journal)
    assert result["receipt"]["total_tokens"] == 21
    assert b"not-for-export" not in b._line(result)
    assert re.fullmatch("[0-9a-f]{64}", journal.read_text().strip())
    parent = {"step": "agent", "answer": prompts.parse("agent", result["answer"])}
    question = packet("scientist", parent=parent)
    assert b._validate(question, set(journal.read_text().splitlines())) == "review_indexing"
    with pytest.raises(ValueError):
        b._validate(packet("scientist", topic="open_access", parent=parent), receipts)
    rows, _ = engine.load("review_indexing")
    for index in range(len(engine.SCHEDULE)):
        response = b._answer(packet("scientist", parent=parent), receipts, journal)
        parsed = prompts.parse("scientist", response["answer"])
        history = parent.get("history", [])
        trial, _ = engine.evaluate(rows, history, parsed["program"])
        trial["hypothesis"] = parsed["hypothesis"]
        parent = {"step": "scientist", "history": history + [trial]}
    report = packet("researcher", parent=parent)
    assert b._answer(report, receipts)["answer"]
    for key in ("decision", "hypothesis", "gate"):
        tampered = {**report, "prompt": report["prompt"].replace('"' + key + '"', '"changed"', 1)}
        assert b._answer(tampered, receipts)["answer"] is None
    assert len(scripted) == 5


def test_private_failure_is_structured(monkeypatch):
    def failure(row, *args, **kwargs):
        row.update(error="untrusted error text", total_tokens=12, model_unavailable=True)
        return "partial answer"
    monkeypatch.setattr(b.desktop, "request", failure)
    reply = b._answer(packet(), set())
    assert reply["answer"] is None and reply["receipt"]["error"] == "invalid_completion"
    assert reply["receipt"]["model_unavailable"] and reply["receipt"]["total_tokens"] == 12
    assert b"untrusted" not in b._line(reply)
    with pytest.raises(ValueError):
        b._result(reply, "f" * 32, "agent")


def test_subprocess_stdio_protocol(monkeypatch, scripted):
    job = packet()
    script = (
        "import json,sys\n"
        f"sys.stdout.buffer.write({b._line(job)!r});sys.stdout.flush()\n"
        "reply=json.loads(sys.stdin.buffer.readline())\n"
        f"assert reply['id']=={job['id']!r} and reply['receipt']['total_tokens']==21\n"
        "sys.stdout.buffer.write(b'stored\\n')\n"
    )
    monkeypatch.setattr(b, "_command", lambda args: [sys.executable, "-B", "-I", "-c", script])
    assert b._pull(options(), set()) == "delivered" and len(scripted) == 1


@pytest.mark.parametrize("env", [{"WEBUI_V2_MODE": "online"}, {"VENUS_EVIDENCE_DESKTOP": "0"}])
def test_no_online_or_disabled_queue(monkeypatch, env):
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(b, "_root", lambda *_: pytest.fail("Unexpected queue"))
    row = {"route": "desktop", "stage": "agent"}
    assert b.request(row, packet()["prompt"], prompts.FIELDS["agent"]) is None
    assert row["error"] == "desktop_unavailable"


@pytest.fixture
def queue(tmp_path, monkeypatch):
    path = tmp_path / "queue"
    monkeypatch.setenv("VENUS_EVIDENCE_QUEUE", str(path))
    if os.name != "posix":  # Exercise the file protocol separately from Linux permission checks.
        path.mkdir()
        monkeypatch.setattr(b, "_root", lambda value: path)
        monkeypatch.setattr(b, "_private", lambda *args: None)
    return b._root(path)


def test_real_notebook_queue_is_single_claim_and_cleanup(queue, tmp_path, scripted):
    with ThreadPoolExecutor(max_workers=2) as pool:
        run = pool.submit(notebook.execute, tmp_path / "book", "agent", "open_access")
        path, item = b._claim(queue, 4)
        assert b._claim(queue, 0.1) is None
        if os.name == "posix":
            assert stat.S_IMODE(path.stat().st_mode) == 0o700
            assert stat.S_IMODE((path / "claimed").stat().st_mode) == 0o600
        b._publish(path / "result", b._answer(item, set()))
        record = run.result(timeout=5)
        assert record["status"] == "complete" and record["total_tokens"] == 21
        assert not list(queue.iterdir())


def test_deadline_cleanup_without_worker(queue, monkeypatch):
    monkeypatch.setattr(b, "_QUEUE_SECONDS", 0.1)
    row = {"route": "desktop", "stage": "agent"}
    assert b.request(row, packet()["prompt"], prompts.FIELDS["agent"]) is None
    assert row["error"] == "timeout" and not list(queue.iterdir())


@pytest.mark.skipif(os.name != "posix", reason="Linux spool permissions")
def test_private_queue_refuses_exposed_directory_and_symlink(tmp_path):
    root = tmp_path / "queue"
    root.mkdir()
    root.chmod(0o755)
    with pytest.raises(ValueError):
        b._root(root)
    root.chmod(0o700)
    alias = tmp_path / "alias"
    alias.symlink_to(root, target_is_directory=True)
    with pytest.raises(ValueError):
        b._root(alias)
    with pytest.raises(ValueError):
        b._root("relative")


@pytest.mark.skipif(os.name != "posix", reason="Linux stdio server")
def test_linux_stdio_server_real_file_exchange(queue, monkeypatch, scripted):
    from pathlib import Path
    # Replace only the SSH process and model.
    monkeypatch.setenv("PYTHONPATH", str(Path(b.__file__).resolve().parents[3]))
    monkeypatch.setattr(b, "_command", lambda _: [
        sys.executable, "-B", "-u", "-m", b.__name__, "--serve", "--queue", str(queue), "--wait", "3"])
    monkeypatch.setattr(b, "_QUEUE_SECONDS", 600)
    job = packet()
    path = queue / job["id"]
    path.mkdir(mode=0o700)
    b._publish(path / "ready", job)
    assert b._pull(options(), set()) == "delivered"
    result = b._read(path / "result")
    assert result["id"] == job["id"] and result["receipt"]["total_tokens"] == 21
