"""Pull one bounded publication-metadata request at a time over authenticated SSH."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import select
import stat
import subprocess
import sys
import threading
import time
import uuid

from ..literature_fallback import desktop
from ..literature_fallback.accounting import usage
from . import adaptive, engine, notebook, prompts

_MAX = 65536
_QUEUE_SECONDS = 600
_CALL_SECONDS = 390
_ERRORS = {"timeout", "invalid_completion", "invalid_event", "unexpected_message", "unexpected_tool",
           "turn_failed", "cli_failed", "desktop_unavailable"}
_BAD = (OSError, ValueError, KeyError, TypeError, OverflowError, RecursionError, subprocess.SubprocessError)


def _line(data):
    encoded = json.dumps(data, separators=(",", ":"), allow_nan=False).encode("ascii") + b"\n"
    if len(encoded) > _MAX:
        raise ValueError("Message too large")
    return encoded


def _parse(raw):
    if len(raw) > _MAX or not raw.endswith(b"\n"):
        raise ValueError("Bad framing")
    obj = json.loads(raw.decode("ascii"), object_pairs_hook=prompts._unique)
    if type(obj) is not dict:
        raise ValueError("Bad message")
    return obj


def _private(path, folder):
    info = path.lstat()
    kind = stat.S_ISDIR if folder else stat.S_ISREG
    if (not kind(info.st_mode) or info.st_uid != os.geteuid()
            or stat.S_IMODE(info.st_mode) != (0o700 if folder else 0o600)):
        raise ValueError("Unsafe queue permissions")


def _root(value):
    path = Path(value)
    if os.name != "posix" or not path.is_absolute() or path.resolve() != path:
        raise ValueError("Private Linux queue required")
    parent = path.parent.stat()
    if (parent.st_uid not in {0, os.geteuid()} or
            (parent.st_mode & 0o022 and not parent.st_mode & stat.S_ISVTX)):
        raise ValueError("Unsafe queue parent")
    path.mkdir(mode=0o700, exist_ok=True)
    _private(path, True)
    return path


def _publish(path, obj):
    data = _line(obj)
    tmp = path.with_suffix(".writing")
    with os.fdopen(os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb") as file:
        file.write(data)
    tmp.replace(path)


def _read(path):
    _private(path, False)
    with path.open("rb") as f:
        return _parse(f.read(_MAX + 1))


def _receipt(row):
    """Limit wire metadata to counters and fixed status codes, even on failure."""
    result = usage(row)
    if row.get("error"):
        result["error"] = row["error"] if row["error"] in _ERRORS else "invalid_completion"
    for key in ("model_unavailable", "https_retry"):
        if row.get(key) is True:
            result[key] = True
    if type(row.get("reconnections")) is int and 0 <= row["reconnections"] <= 1000:
        result["reconnections"] = row["reconnections"]
    return result


def _result(obj, ident, step):
    if set(obj) != {"id", "answer", "receipt"} or obj["id"] != ident or type(obj["receipt"]) is not dict:
        raise ValueError("Mismatched result")
    receipt = _receipt(obj["receipt"])
    if receipt.get("error"):
        return {"id": ident, "answer": None, "receipt": receipt}
    prompts.parse(step, obj["answer"])
    return {"id": ident, "answer": obj["answer"], "receipt": receipt}


def request(row, prompt, fields):
    """Server adapter. Called exclusively after local desktop session authorization."""
    directory = None
    row.update(transport="ssh-stdio", requested=notebook.MODEL, effort="ultra")
    try:
        step = row["stage"]
        if (os.environ.get("VENUS_EVIDENCE_DESKTOP") != "1"
                or os.environ.get("WEBUI_V2_MODE", "local").strip().lower() != "local"
                or row.get("route") != "desktop" or fields != prompts.FIELDS[step]):
            raise ValueError("Disabled")
        root = _root(os.environ["VENUS_EVIDENCE_QUEUE"])
        path = root / uuid.uuid4().hex
        path.mkdir(mode=0o700)
        directory = path
        stop = time.monotonic() + _QUEUE_SECONDS
        _publish(path / "ready", {"step": step, "id": path.name, "prompt": prompt,
                                  "until": time.time() + _QUEUE_SECONDS})
        while time.monotonic() < stop:
            if (path / "result").exists():
                answer = _result(_read(path / "result"), path.name, step)
                row.update(answer["receipt"])
                return answer["answer"]
            if not (path / "claimed").exists() and stop - time.monotonic() < _CALL_SECONDS:
                break
            time.sleep(0.2)
        row["error"] = "timeout"
    except _BAD:
        row["error"] = "desktop_unavailable"
    finally:
        if directory is not None:
            for name in ("ready", "claimed", "result", "ready.writing", "result.writing"):
                (directory / name).unlink(missing_ok=True)
            directory.rmdir()
    return None


def _claim(root, wait):
    end = time.monotonic() + wait
    while time.monotonic() < end:
        for path in root.iterdir():
            if not notebook.ID.fullmatch(path.name):
                continue
            try:
                _private(path, True)
                (path / "ready").rename(path / "claimed")
                item = _read(path / "claimed")
                if item["id"] == path.name and _CALL_SECONDS <= item["until"] - time.time() <= _QUEUE_SECONDS:
                    return path, item
            except FileNotFoundError:
                continue  # Another worker already claimed it or the sender expired.
        time.sleep(0.25)
    return None


def _receive(fd, seconds):
    end = time.monotonic() + seconds
    buf = bytearray()
    while len(buf) <= _MAX:
        if not select.select([fd], [], [], max(0, end - time.monotonic()))[0]:
            raise ValueError("No reply")
        chunk = os.read(fd, 4096)
        if not chunk:
            raise ValueError("Disconnected")
        buf.extend(chunk)
        if b"\n" in chunk:
            return _parse(buf)
    raise ValueError("Reply too large")


def _serve(queue, wait):
    claim = _claim(_root(queue), wait)
    if claim is None:
        print("idle", flush=True)
        return
    path, item = claim
    sys.stdout.buffer.write(_line(item))
    sys.stdout.buffer.flush()
    try:
        obj = _result(_receive(sys.stdin.fileno(), min(_CALL_SECONDS, item["until"] - time.time())),
                      path.name, item["step"])
    except _BAD:
        obj = {"id": path.name, "answer": None, "receipt": {"error": "invalid_completion"}}
    _publish(path / "result", obj)
    print("stored", flush=True)


def _fingerprint(topic, text, policy=None):
    return hashlib.sha256(json.dumps([topic, text, policy], sort_keys=True).encode()).hexdigest()


def _validate(item, receipts):
    """Recreate the exact prompt locally. Only previously witnessed prose may reappear."""
    if (set(item) != {"id", "step", "prompt", "until"} or not notebook.ID.fullmatch(item["id"])
            or type(item["until"]) not in (float, int) or not (0 < item["until"] < 1e12)):
        raise ValueError("Unexpected envelope")
    step = item["step"]
    text = item["prompt"]
    if step not in prompts.FIELDS or not isinstance(text, str) or len(text) > 32000:
        raise ValueError("Unknown request")
    data = _parse(text.partition("\nEvidence:\n")[2].encode("ascii") + b"\n")
    topic, trials = data["target"], data["prior_trials"]
    if (topic not in engine.TOPICS or type(trials) is not list or len(trials) > len(engine.SCHEDULE)
            or step == "agent" and trials or step == "scientist" and len(trials) == len(engine.SCHEDULE)):
        raise ValueError("Unknown task")
    rows, _ = engine.load(topic)
    history = []
    parent = {"history": history}
    if type(data.get("context")) is not dict:
        raise ValueError("Invalid trial context")
    mode = data["context"].get("governor", adaptive.ORIGINAL)
    if mode not in adaptive.GOVERNORS:
        raise ValueError("Unknown governor")
    scope = topic if mode == adaptive.ORIGINAL else topic + "/" + mode
    for trial in trials:
        spec = engine.policy(trial["policy"])
        if spec in [engine.policy(engine.FOUNDER)] + [r["proposed"] for r in history]:
            raise ValueError("Repeated policy")
        if _fingerprint(scope, trial["hypothesis"], spec) not in receipts:
            raise ValueError("Unrecognized prior hypothesis")
        result, _ = adaptive.evaluate(rows, history, spec, mode)
        result["hypothesis"] = trial["hypothesis"]
        history.append(result)
    if "question" in data["context"]:
        question = data["context"]["question"]
        if history or step == "agent" or _fingerprint(scope, question) not in receipts:
            raise ValueError("Unrecognized prior question")
        parent.update(step="agent", answer={"question": question})
    elif step == "researcher" and not history:
        raise ValueError("Missing parent")
    expected, *_ = notebook._prepare(rows, {"topic": topic, "step": step, "governor": mode}, parent)
    if text != expected:
        raise ValueError("Snapshot, trial or template mismatch")
    return scope


def _answer(item, receipts, journal=None):
    row, raw = {}, None
    try:
        topic = _validate(item, receipts)
        step = item["step"]
        raw = desktop.request(row, item["prompt"], prompts.FIELDS[step], evidence=True)
        if not row.get("error"):
            value = prompts.parse(step, raw)
            if step != "researcher":
                key = _fingerprint(topic, value.get("question", value.get("hypothesis")), value.get("program"))
                if journal:
                    with os.fdopen(os.open(journal, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600), "a") as f:
                        f.write(key + "\n")
                receipts.add(key)
    except _BAD:
        row["error"] = "invalid_completion"
    return {"id": item["id"], "answer": None if row.get("error") else raw, "receipt": _receipt(row)}


def _command(args):
    if type(args.wait) is not int or not 1 <= args.wait <= 3600:
        raise ValueError("Invalid wait")
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,126}", args.host or ""):
        raise ValueError("SSH host alias required")
    paths = [args.repo, args.queue] + ([args.python] if args.python != "python3" else [])
    for path in paths:
        if (not re.fullmatch(r"(?:/[A-Za-z0-9_.-]+)+", path or "") or
                any(part in {".", ".."} for part in path.split("/"))):
            raise ValueError("Simple absolute POSIX paths required")
    # Only locally supplied, validated paths enter this fixed command. All job data uses pipes.
    remote = (f"cd {args.repo} && PYTHONPATH=src {args.python} -B -u -m "
              f"agent.scientist.evidence_lab.bridge --serve --queue {args.queue} --wait {args.wait}")
    return ["ssh", "-T", "-oBatchMode=yes", "-oStrictHostKeyChecking=yes",
            "-oClearAllForwardings=yes", "-oForwardAgent=no", "-oForwardX11=no",
            "-oConnectTimeout=12", "-oServerAliveInterval=15", "-oServerAliveCountMax=2",
            "--", args.host, remote]


def _pull(args, receipts):
    with subprocess.Popen(_command(args), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL) as proc:
        # Bound pipe operations on Windows as well as POSIX.
        timer = threading.Timer(args.wait + _CALL_SECONDS + 30, proc.kill)
        timer.start()
        try:
            line = proc.stdout.readline(_MAX + 1)
            if line == b"idle\n":
                return "idle"
            item = _parse(line)
            if not notebook.ID.fullmatch(item["id"]):
                raise ValueError("Invalid job")
            result = _answer(item, receipts, args.receipts)
            proc.stdin.write(_line(result))
            proc.stdin.flush()
            if proc.stdout.readline(16) != b"stored\n" or proc.wait(timeout=10):
                raise ValueError("Unconfirmed delivery")
            return "failed" if result["receipt"].get("error") else "delivered"
        finally:
            timer.cancel()
            if proc.poll() is None:
                proc.kill()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host")
    parser.add_argument("--repo")
    parser.add_argument("--python", default="python3")
    parser.add_argument("--queue", required=True)
    parser.add_argument("--wait", type=int, default=120)
    parser.add_argument("--count", type=int, default=1)
    parser.add_argument("--receipts", type=Path)
    parser.add_argument("--serve", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if not (1 <= args.count <= 64 and 1 <= args.wait <= 3600):
        parser.error("Expected count 1–64 and wait 1–3600 seconds.")
    try:
        if args.serve:
            _serve(args.queue, args.wait)
            return 0
        receipts = set()
        if args.receipts and args.receipts.exists():
            receipts.update(args.receipts.read_text(encoding="ascii").splitlines())
        failed = False
        for index in range(args.count):
            status = _pull(args, receipts)
            print(f"{index + 1}/{args.count} {status}", flush=True)
            if status == "idle":
                return 2
            failed |= status == "failed"
        return int(failed)
    except _BAD:
        print("Evidence transfer failed.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
