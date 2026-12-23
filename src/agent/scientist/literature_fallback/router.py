"""OpenRouter free-only transport. An optional SSH worker keeps the key on its host."""

import argparse
import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

from .accounting import usage

MODEL = "openrouter/free"


def _name(value):
    if isinstance(value, str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9./:_-]{0,160}", value):
        return value
    return None


def _post(prompt, env_file):
    import httpx

    if env_file:
        from dotenv import dotenv_values

        key = dotenv_values(env_file, interpolate=False).get("OPENROUTER_API_KEY")
    else:
        key = os.environ.get("OPENROUTER_API_KEY")
    if not key:
        return {"error": "key_unavailable"}
    response = httpx.post(
        "https://openrouter.ai/api/v1/chat/completions",
        headers={"Authorization": "Bearer " + key},
        json={
            "model": MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 4096,
            "temperature": 0.1,
        },
        timeout=httpx.Timeout(160, connect=12),
        follow_redirects=False,
    )
    result = {"http": response.status_code}
    try:
        packet = response.json()
    except ValueError:
        return {**result, "error": "non_json_response"}
    if not isinstance(packet, dict):
        return {**result, "error": "invalid_response"}
    result.update(usage=usage(packet.get("usage")))
    model = _name(packet.get("model"))
    if model and key in model:
        return {**result, "error": "unsafe_response"}
    result["model"] = model
    if not response.is_success or "error" in packet:
        return {**result, "error": "provider_error"}
    choices = packet.get("choices")
    if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
        return {**result, "error": "missing_choice"}
    choice = choices[0]
    message = choice.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    reason = _name(choice.get("finish_reason"))
    if reason and key in reason:
        return {**result, "error": "unsafe_response"}
    result["finish_reason"] = reason
    if isinstance(content, str) and len(content) <= 6000:
        try:
            decoded = json.loads(content)
        except (ValueError, RecursionError):
            return {**result, "error": "invalid_json"}
        if key in content or key in json.dumps(decoded, ensure_ascii=False):
            return {**result, "error": "unsafe_response"}
        result["answer"] = content
    return result


def _remote(prompt, args):
    # The host is a configured SSH alias. The prompt is stdin, never shell text.
    cmd = [args.remote_python, "-m", "agent.scientist.literature_fallback.router"]
    if args.env_file:
        cmd.extend(["--env-file", args.env_file])
    worker = f"cd {shlex.quote(args.remote_root)} && PYTHONPATH=src {shlex.join(cmd)}"
    process = subprocess.run(
        [
            "ssh",
            "-T",
            "-o",
            "BatchMode=yes",
            "-o",
            "ForwardAgent=no",
            "-o",
            "ClearAllForwardings=yes",
            "-o",
            "ConnectTimeout=15",
            "--",
            args.free_ssh,
            worker,
        ],
        env={
            k: v
            for k, v in os.environ.items()
            if k.upper()
            in {
                "PATH",
                "HOME",
                "USER",
                "SSH_AUTH_SOCK",
                "SYSTEMROOT",
                "WINDIR",
                "USERPROFILE",
                "PROGRAMDATA",
                "USERNAME",
                "HOMEDRIVE",
                "HOMEPATH",
                "TEMP",
                "TMP",
                "LANG",
                "LC_ALL",
            }
        },
        input=prompt.encode(),
        capture_output=True,
        timeout=200,
        check=True,
    )
    return json.loads(process.stdout)


def request(row, prompt, args):
    packet = _remote(prompt, args) if args.free_ssh else _post(prompt, args.env_file)
    if not isinstance(packet, dict):
        raise ValueError("Malformed worker packet")
    row.update(usage(packet.get("usage")))
    status = packet.get("http")
    row.update(
        http=status if type(status) is int else None,
        actual_model=_name(packet.get("model")),
        finish_reason=_name(packet.get("finish_reason")),
    )
    if row["cost_usd"] not in (None, 0):
        row["error"] = "nonzero_cost"
    elif packet.get("error") or row["http"] != 200:
        row["error"] = _name(packet.get("error")) or "provider_error"
    elif row["cost_usd"] is None:
        row["error"] = "unverified_cost"
    elif row["finish_reason"] != "stop":
        row["error"] = "incomplete_answer"
    return packet.get("answer")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", type=Path)
    options = parser.parse_args()
    try:
        raw = sys.stdin.buffer.read(65537)
        answer = {"error": "oversized_prompt"} if len(raw) > 65536 else _post(raw.decode(), options.env_file)
    except Exception as exc:
        answer = {"error": type(exc).__name__}
    print(json.dumps(answer, allow_nan=False))
