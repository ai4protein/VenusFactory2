"""Opt-in data-only desktop delivery with explicit provider diagnostics.

The earlier runner is fingerprinted by historical studies. Reuse its decoder
without changing how a past receipt is interpreted. Never log stderr text.
"""
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from agent.scientist.literature_fallback import desktop


def decode(row, stdout, stderr, *, timeout=False):
    models = set()
    unavailable = re.compile(rb"model[ _-](?:not[ _-]found|unavailable|not[ _-]supported)|"
                             rb"model[^\r\n]{0,120}(?:does not exist|is not supported|is unavailable)",
                             re.I)
    lines = stdout.splitlines()
    if unavailable.search(stderr):
        row["model_unavailable"] = True
    for line in lines:
        try:
            event = json.loads(line)
        except (ValueError, UnicodeError):
            continue
        if not isinstance(event, dict):
            continue
        if event.get("type") in ("error", "turn.failed", "response.failed") and unavailable.search(line):
            row["model_unavailable"] = True
        for data in (event, event.get("response"), event.get("turn")):
            if isinstance(data, dict) and isinstance(data.get("model"), str):
                models.add(data["model"] if re.fullmatch(r"[a-zA-Z0-9/._+-]{1,96}", data["model"])
                           else "invalid-model-field")
    if models:
        row["actual_model"] = next(iter(models)) if len(models) == 1 else "multiple-models"
    answer = desktop._events(row, desktop._transport_notices(row, lines))
    if timeout:
        row["error"] = "timeout"
        return None
    if row.get("model_unavailable"):
        row["error"] = "model_unavailable"
    elif row.get("actual_model") not in (None, "gpt-6.3-astra"):
        row["error"] = "model_mismatch"
    return answer


def request(row, prompt, fields, *, evidence):
    if not evidence or (row["requested"], row["effort"]) != ("gpt-6.3-astra", "ultra"):
        raise ValueError("Local evidence profile only")
    exe = os.environ["CODEX_APP_RUNTIME_CLI_PATH"]
    allowed = set(("PATH HOME USER LANG LC_ALL TMP TEMP TMPDIR CODEX_HOME SYSTEMROOT WINDIR COMSPEC "
                   "USERNAME USERPROFILE APPDATA LOCALAPPDATA PROGRAMDATA PROGRAMFILES PATHEXT "
                   "HOMEDRIVE HOMEPATH SSL_CERT_FILE").split())
    env = {k:v for k, v in os.environ.items() if k.upper() in allowed}
    with TemporaryDirectory() as tmp:
        desktop.save(Path(tmp)/"schema.json", dict(type="object", required=list(fields),
                     additionalProperties=False, properties={k:dict(type="string") for k in fields}))
        version = subprocess.check_output([exe, "--version"], timeout=12, env=env, cwd=tmp,
                                          stderr=subprocess.DEVNULL).strip()
        if re.fullmatch(rb"codex-cli [a-zA-Z0-9_.+-]+", version):
            row["version"] = version.decode()
        cmd = [exe, "exec", "--model", "gpt-6.3-astra", "-c", 'model_reasoning_effort="ultra"',
               "--disable", "shell_tool", "--disable", "multi_agent", "--ephemeral",
               "--ignore-user-config", "--sandbox", "read-only", "--skip-git-repo-check",
               "--color", "never", "--json", "--output-schema", "schema.json", "-"]
        try:
            proc = subprocess.run(cmd, input=prompt.encode(), cwd=tmp, env=env,
                                  capture_output=True, timeout=360)
        except subprocess.TimeoutExpired as err:
            return decode(row, err.stdout or b"", err.stderr or b"", timeout=True)
        row["exit"] = proc.returncode
        return decode(row, proc.stdout, proc.stderr)
