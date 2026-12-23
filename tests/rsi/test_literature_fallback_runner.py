"""Exercise both transports offline. No live provider, SSH connection or desktop quota."""

import csv
import json
import subprocess
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

from agent.scientist.literature_fallback import accounting, desktop
from agent.scientist.literature_fallback.__main__ import main
from agent.scientist.literature_fallback.prompts import BUILD, FEEDBACK, IDEA, INTRO

IDEA_DATA = {"name": "review", "proposal": "verify the audit", "failure": "shift"}
RULE = {"expr": "revised < 0 and audit_gain < 0"}
ROOT = Path(__file__).resolve().parents[2] / "docs/rsi/codex-fallback"


def read(path):
    return json.loads(path.read_bytes())


def free(content=None, *, http=200, cost=0, finish="stop"):
    if http != 200:
        return httpx.Response(http, json={"error": {"message": "sensitive details"}})
    return httpx.Response(
        http,
        json={
            "model": "sample/test:free",
            "choices": [{"message": {"content": json.dumps(content)}, "finish_reason": finish}],
            "usage": {
                "prompt_tokens": 15,
                "completion_tokens": 8,
                "prompt_tokens_details": {"cached_tokens": 2},
                "completion_tokens_details": {"reasoning_tokens": 3},
                "cost": cost,
            },
        },
    )


def events(data):
    return b"\n".join(
        json.dumps(x).encode()
        for x in [
            {"type": "thread.started"},
            {"type": "item.completed", "item": {"type": "agent_message", "text": json.dumps(data)}},
            {
                "type": "turn.completed",
                "usage": {
                    "input_tokens": 37,
                    "output_tokens": 12,
                    "cached_input_tokens": 30,
                    "reasoning_output_tokens": 8,
                },
            },
        ]
    )


@pytest.fixture
def rig(tmp_path, monkeypatch):
    folder = tmp_path / "out"
    calls = []
    responses = []
    monkeypatch.setenv("CODEX_APP_RUNTIME_CLI_PATH", "fixture-cli")
    monkeypatch.setenv("OPENROUTER_API_KEY", "dummy-private-key")
    monkeypatch.setenv("OPENAI_API_KEY", "dummy-billing-key")

    def post(url, **kwargs):
        calls.append("router")
        assert url == "https://openrouter.ai/api/v1/chat/completions"
        assert kwargs["json"]["model"] == "openrouter/free" and kwargs["follow_redirects"] is False
        assert kwargs["headers"]["Authorization"] == "Bearer dummy-private-key"
        return responses.pop(0)

    def cli(cmd, **kwargs):
        calls.append("desktop")
        assert cmd[:2] == ["fixture-cli", "exec"] and "--ephemeral" in cmd
        assert cmd[cmd.index("--sandbox") + 1] == "read-only" and "--ignore-user-config" in cmd
        assert b"do-not-forward" not in kwargs["input"]
        assert "OPENROUTER_API_KEY" not in kwargs["env"] and "OPENAI_API_KEY" not in kwargs["env"]
        assert not (Path(kwargs["cwd"]) / ".env").exists()
        fields = read(Path(kwargs["cwd"]) / "schema.json")["required"]
        return SimpleNamespace(
            returncode=0, stdout=events(RULE if fields == ["expr"] else IDEA_DATA), stderr=b"private"
        )

    monkeypatch.setattr(httpx, "post", post)
    monkeypatch.setattr(subprocess, "check_output", lambda *a, **kw: b"codex-cli 0.179.0")
    monkeypatch.setattr(subprocess, "run", cli)
    return SimpleNamespace(
        folder=folder, calls=calls, responses=responses, run=lambda *args: main(["--output", str(folder), *args])
    )


def test_success_never_starts_codex(rig, monkeypatch):
    monkeypatch.delenv("CODEX_APP_RUNTIME_CLI_PATH")
    rig.responses.extend([free(IDEA_DATA), free(RULE)])
    assert rig.run("--desktop") == 0
    assert rig.calls == ["router", "router"]
    status = read(rig.folder / "status.json")
    assert status["proposal_from"] == "router" and status["deployed"] is False
    assert status["total_tokens"] == {"reported_sum": 46, "unknown": 0}
    assert status["cached_input_tokens"]["reported_sum"] == 4
    assert status["reasoning_output_tokens"]["reported_sum"] == 6
    original = (rig.folder / "tokens.csv").read_bytes()
    with pytest.raises(SystemExit):
        rig.run()
    assert (rig.folder / "tokens.csv").read_bytes() == original


@pytest.mark.parametrize("bad", [free(http=404), free(IDEA_DATA, finish="length"), free({"name": "bad"})])
def test_retry_requires_opt_in(rig, bad):
    rig.responses.append(bad)
    assert rig.run() == 1
    assert rig.calls == ["router"]
    assert read(rig.folder / "status.json")["proposal_from"] is None


def test_codex_fallback_preserves_unknowns(rig):
    rig.responses.append(free(http=404))
    assert rig.run("--desktop") == 0
    assert rig.calls == ["router", "desktop", "desktop"]
    usage = read(rig.folder / "usage.json")
    assert usage["all"]["total_tokens"] == {"reported_sum": 98, "unknown": 1}
    assert usage["all"]["cost_usd"] == {"reported_sum": None, "unknown": 3}
    with (rig.folder / "tokens.csv").open(encoding="utf8") as f:
        rows = list(csv.DictReader(f))
    assert [r["stage"] for r in rows] == ["idea", "idea", "implementation"]
    assert rows[0]["total_tokens"] == "" and rows[0]["http"] == "404" and rows[0]["status"] == "failed"
    assert rows[1]["version"] == "codex-cli 0.179.0"
    assert rows[1]["prompt_sha256"] == rows[0]["prompt_sha256"]
    assert read(rig.folder / "codex/implementation/parsed.json") == RULE
    for p in rig.folder.rglob("*"):
        if p.is_file():
            assert b"private" not in p.read_bytes() and b"sensitive details" not in p.read_bytes()


def test_free_invalid_implementation_starts_new_idea(rig):
    rig.responses.extend([free({**IDEA_DATA, "proposal": "do-not-forward"}), free({"expr": "obj.run()"})])
    assert rig.run("--desktop") == 0
    assert rig.calls == ["router", "router", "desktop", "desktop"]
    assert read(rig.folder / "router/implementation/receipt.json")["status"] == "failed"
    assert read(rig.folder / "status.json")["total_tokens"]["reported_sum"] == 144


def test_nonzero_cost_stops_all_routes(rig):
    rig.responses.append(free(IDEA_DATA, cost=0.001))
    assert rig.run("--desktop") == 1
    assert rig.calls == ["router"]
    assert read(rig.folder / "router/idea/receipt.json")["error"] == "nonzero_cost"


def test_timeout_is_counted_without_logging_exception(rig, monkeypatch):
    def timeout(*a, **kw):
        raise httpx.TimeoutException("sensitive details")

    monkeypatch.setattr(httpx, "post", timeout)
    assert rig.run("--desktop") == 0
    row = read(rig.folder / "router/idea/receipt.json")
    assert row["error"] == "TimeoutException" and "sensitive" not in str(row)


def test_missing_credentials_are_auditable(rig, monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY")
    monkeypatch.delenv("CODEX_APP_RUNTIME_CLI_PATH")
    assert rig.run("--desktop") == 1
    assert not rig.calls
    assert read(rig.folder / "router/idea/receipt.json")["error"] == "key_unavailable"
    assert read(rig.folder / "codex/idea/receipt.json")["error"] == "desktop_unavailable"


def test_ssh_worker_keeps_prompts_and_keys_out_of_command(rig, monkeypatch):
    def ssh(cmd, **kw):
        assert cmd[0] == "ssh" and cmd[-2] == "research"
        assert "dummy" not in str(cmd) and "research path" in cmd[-1]
        assert "screening" not in str(cmd) and b"screening" in kw["input"]
        return SimpleNamespace(stdout=b'{"http":404,"error":"provider_error"}')

    monkeypatch.setattr(subprocess, "run", ssh)
    assert rig.run("--free-ssh", "research", "--remote-root", "/research path", "--env-file", ".env") == 1
    assert read(rig.folder / "router/idea/receipt.json")["http"] == 404


@pytest.mark.parametrize(
    "options", [["--free-ssh=--help", "--remote-root", "/repo"], ["--free-ssh", "host"], ["--remote-root", "/repo"]]
)
def test_malformed_ssh_rejected_before_requests(rig, options):
    with pytest.raises(SystemExit):
        rig.run(*options)
    assert not rig.calls and not rig.folder.exists()


@pytest.mark.parametrize(
    "line",
    [
        b'{"type":"turn.failed"}',
        b'{"type":"item.started","item":{"type":"command_execution"}}',
        b"invalid",
    ],
)
def test_invalid_cli_events_never_promoted(line):
    row = {"exit": 0}
    desktop._events(row, [line, *events(RULE).splitlines()])
    assert row.get("error") and row["total_tokens"] == 49


def test_unknown_cost_preserved_on_successful_http(rig):
    rig.responses.append(free(IDEA_DATA, cost=None))
    assert rig.run() == 1
    row = read(rig.folder / "router/idea/receipt.json")
    assert row["error"] == "unverified_cost" and row["cost_usd"] is None and row["total_tokens"] == 23


def test_duplicate_turns_have_unknown_usage():
    row = {"exit": 0}
    desktop._events(row, events(RULE).splitlines() * 2)
    assert row["error"] and row["total_tokens"] is None


def test_credential_echo_redacted(rig):
    rig.responses.append(free({**IDEA_DATA, "name": "dummy-private-key"}))
    assert rig.run() == 1
    assert read(rig.folder / "router/idea/receipt.json")["error"] == "unsafe_response"
    assert not any(b"dummy-private-key" in p.read_bytes() for p in rig.folder.rglob("*") if p.is_file())


def test_duplicate_fields_rejected():
    from agent.scientist.literature_fallback.__main__ import _parse

    with pytest.raises(ValueError):
        _parse('{"expr":"revised > 0","expr":"revised < 0"}', ("expr",))


def test_keyboard_interrupt_writes_receipts(rig, monkeypatch):
    def interrupt(*args, **kwargs):
        raise KeyboardInterrupt

    monkeypatch.setattr(httpx, "post", interrupt)
    with pytest.raises(KeyboardInterrupt):
        rig.run("--desktop")
    assert read(rig.folder / "router/idea/receipt.json")["status"] == "interrupted"
    assert read(rig.folder / "status.json")["total_tokens"]["unknown"] == 1
    assert not rig.calls


def test_counter_integrity():
    bad = accounting.usage({"input_tokens": False, "output_tokens": -1, "cost": float("nan")})
    assert all(v is None for v in bad.values())
    assert accounting.usage({"total_tokens": 13})["total_tokens"] == 13
    assert accounting.usage({"input_tokens": 42})["total_tokens"] is None


def test_published_snapshots_match_original_export_bytes():
    hashes = read(ROOT / "provenance.json")["source_files_sha256"]
    assert set(hashes) == {
        "tokens.csv",
        "usage.json",
        "all-events.csv",
        "comparison.json",
        "decisions.csv",
        "plan.md",
        "extension.md",
    }
    for name, expected in hashes.items():
        assert sha256((ROOT / name).read_bytes()).hexdigest() == expected


def test_archived_prompts():
    candidates = read(ROOT / "candidates.json")
    with (ROOT / "tokens.csv").open(encoding="utf8") as f:
        for row in csv.DictReader(f):
            if row["stage"] == "idea":
                prompt = INTRO + (FEEDBACK if row["round"] == "2" else "") + IDEA
            else:
                key = row["route"] + ("_2" if row["round"] == "2" else "")
                proposal = {k: v for k, v in candidates[key].items() if k != "expr"}
                prompt = INTRO + BUILD + json.dumps(proposal, sort_keys=True, ensure_ascii=False)
            assert sha256(prompt.encode()).hexdigest() == row["prompt_sha256"]
