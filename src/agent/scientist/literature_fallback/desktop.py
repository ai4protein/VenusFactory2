"""Read exactly one structured response from an opt-in desktop Codex session."""

import json
import os
import re
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from .accounting import save, usage


def _events(row, lines):
    answer = None
    completions = 0
    for line in lines:
        try:
            event = json.loads(line)
        except (ValueError, UnicodeError):
            row["error"] = "invalid_event"
            continue
        if not isinstance(event, dict):
            row["error"] = "invalid_event"
            continue
        kind = event.get("type")
        if kind == "turn.completed":
            if completions or answer is None:
                row["error"] = "invalid_completion"
            # Duplicate completions have ambiguous billing. Retain an unknown counter.
            row.update(usage(None if completions else event.get("usage")))
            completions += 1
        elif kind in {"error", "turn.failed"}:
            row["error"] = "turn_failed"
        elif kind in {"item.started", "item.completed"}:
            item = event.get("item") or {}
            if not isinstance(item, dict) or item.get("type") not in {"agent_message", "reasoning"}:
                row["error"] = "unexpected_tool"
            elif kind == "item.completed" and item["type"] == "agent_message":
                if answer is not None or completions:
                    row["error"] = "unexpected_message"
                answer = item.get("text")
    if completions != 1 or row.get("exit") != 0:
        row.setdefault("error", "cli_failed")
    return answer


def request(row, prompt, fields, *, evidence=False):
    exe = os.environ.get("CODEX_APP_RUNTIME_CLI_PATH")
    if not exe:
        row["error"] = "desktop_unavailable"
        return None
    schema = {
        "type": "object",
        "properties": {field: {"type": "string"} for field in fields},
        "required": list(fields),
        "additionalProperties": False,
    }
    allowed = {
        "PATH",
        "HOME",
        "USER",
        "LANG",
        "LC_ALL",
        "TMP",
        "TEMP",
        "TMPDIR",
        "CODEX_HOME",
        "SYSTEMROOT",
        "WINDIR",
        "COMSPEC",
        "USERNAME",
        "USERPROFILE",
        "APPDATA",
        "LOCALAPPDATA",
        "PROGRAMDATA",
        "PROGRAMFILES",
        "PATHEXT",
        "HOMEDRIVE",
        "HOMEPATH",
        "SSL_CERT_FILE",
    }
    env = {k: v for k, v in os.environ.items() if k.upper() in allowed}
    with TemporaryDirectory() as tmp:
        save(Path(tmp) / "schema.json", schema)
        version = subprocess.check_output([exe, "--version"], timeout=12, env=env, cwd=tmp, stderr=subprocess.DEVNULL)
        if re.fullmatch(rb"codex-cli [a-zA-Z0-9_.+-]+", version.strip()):
            row["version"] = version.decode().strip()
        command = [
            exe,
            "exec",
            "--ephemeral",
            "--ignore-user-config",
            "--sandbox",
            "read-only",
            "--skip-git-repo-check",
            "--color",
            "never",
            "--json",
            "--output-schema",
            "schema.json",
            "-",
        ]
        if evidence:
            # This profile can only propose a data structure. Do not offer a shell.
            command[2:2] = [
                "--model", "gpt-6.3-astra", "-c", 'model_reasoning_effort="ultra"',
                "--disable", "shell_tool", "--disable", "multi_agent",
            ]
            row.update(requested="gpt-6.3-astra", effort="ultra")
        try:
            proc = subprocess.run(command, input=prompt.encode(), cwd=tmp, env=env, capture_output=True,
                                  timeout=360 if evidence else 170)
        except subprocess.TimeoutExpired as exc:
            _events(row, (exc.stdout or b"").splitlines())
            row["error"] = "timeout"
            return None
        row["exit"] = proc.returncode
        lines = proc.stdout.splitlines()
        if evidence:
            lines = _transport_notices(row, lines)
        return _events(row, lines)


def _transport_notices(row, lines):
    """A completed turn can include reconnect notices and an HTTPS transport switch."""
    messages = []
    for line in lines:
        try:
            event = json.loads(line)
        except (ValueError, UnicodeError):
            messages.append(line)
            continue
        if isinstance(event, dict):
            item = event.get("item")
            if (event.get("type") == "error" and isinstance(event.get("message"), str)
                    and event["message"].startswith("Reconnecting... ")):
                row["reconnections"] = row.get("reconnections", 0) + 1
                continue
            if (event.get("type") == "item.completed" and isinstance(item, dict)
                    and item.get("type") == "error" and item.get("severity") == "warning"
                    and str(item.get("message")).startswith("Falling back from WebSockets to HTTPS")):
                row["https_retry"] = True
                continue
            if event.get("type") == "turn.failed" and "model_not_found" in line.decode(errors="replace"):
                row["model_unavailable"] = True
        messages.append(line)
    return messages
