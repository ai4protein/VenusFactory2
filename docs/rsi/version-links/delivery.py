"""One reserved desktop Codex delivery for anonymous numerical evidence.

Receipts contain private prompt and answer text. Public projections must omit
both. Event timing starts immediately before exec, after the version check.
The observed completion time is separate from successful validation and exit.
"""
from datetime import datetime, timezone
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread
import time


MODEL = "gpt-6.3-astra"
EFFORT = "ultra"
LIMIT = 8_000
COUNTERS = ("input_tokens", "output_tokens", "total_tokens", "cached_input_tokens",
            "reasoning_output_tokens")
ENV = frozenset(("PATH HOME USER LANG LC_ALL TMP TEMP TMPDIR CODEX_HOME SYSTEMROOT WINDIR "
                 "COMSPEC USERNAME USERPROFILE APPDATA LOCALAPPDATA PROGRAMDATA PROGRAMFILES "
                 "PATHEXT HOMEDRIVE HOMEPATH SSL_CERT_FILE").split())
UNAVAILABLE = re.compile(rb"model[ _-](?:not[ _-]found|unavailable|not[ _-]supported)|"
                         rb"model[^\r\n]{0,120}(?:does not exist|is not supported|is unavailable)",
                         re.I)


def _utc():
    return datetime.now(timezone.utc).isoformat()


def _save(path, data):
    """Exclusive creation. A failed write leaves evidence and blocks replay."""
    flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0)
    with os.fdopen(os.open(path, flags, 0o600), "w", encoding="utf8", newline="\n") as stream:
        json.dump(data, stream, ensure_ascii=True, allow_nan=False, indent=2, sort_keys=True)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def _unique(pairs):
    if len(set(k for k, _ in pairs)) != len(pairs):
        raise ValueError("Duplicate key")
    return dict(pairs)


def _counts(usage):
    """Keep unknowns distinct from measured zeros. Details are nested subsets."""
    if usage is None:
        return dict.fromkeys(COUNTERS)
    if type(usage) is not dict:
        raise ValueError("Usage type")

    def number(*aliases):
        values = []
        for key in aliases:
            v = usage
            for part in key.split("."):
                if v is None:
                    break
                if type(v) is not dict:
                    raise ValueError("Usage container")
                v = v.get(part)
            if v is not None:
                if type(v) is not int or not 0 <= v < 2**63:
                    raise ValueError("Usage counter")
                values.append(v)
        if len(set(values)) > 1:
            raise ValueError("Conflicting counters")
        return values[0] if values else None

    i = number("input_tokens", "prompt_tokens")
    o = number("output_tokens", "completion_tokens")
    total = number("total_tokens")
    cached = number("cached_input_tokens", "input_tokens_details.cached_tokens",
                    "prompt_tokens_details.cached_tokens")
    reasoning = number("reasoning_output_tokens", "output_tokens_details.reasoning_tokens",
                       "completion_tokens_details.reasoning_tokens")
    if i is not None and o is not None:
        if i+o >= 2**63 or total not in (None, i+o):
            raise ValueError("Inconsistent total")
        total = i+o
    for subset, parent in ((cached, i), (reasoning, o), (i, total), (o, total)):
        if subset is not None and parent is not None and subset > parent:
            raise ValueError("Counter exceeds parent")
    return dict(zip(COUNTERS, (i, o, total, cached, reasoning), strict=True))


class _Turn:
    def __init__(self):
        self.events = []
        self.problems = []
        self.thread = self.started = False
        self.answer = None
        self.completions = []
        self.counters = dict.fromkeys(COUNTERS)
        self.reconnects = 0
        self.https = False
        self.model = None
        self.unavailable = False

    def fail(self, code):
        if code not in self.problems:
            self.problems.append(code)

    def note(self, kind, elapsed):
        if len(self.events) < 4096:
            self.events.append([kind, round(elapsed, 6)])
        else:
            self.fail("event_limit")

    def observe(self, line, elapsed):
        try:
            event = json.loads(line, object_pairs_hook=_unique)
            if type(event) is not dict or type(event.get("type")) is not str:
                raise ValueError("Bad event")
        except (ValueError, RecursionError):
            self.note("invalid", elapsed)
            self.fail("invalid_event")
            return
        for data in (event, event.get("turn"), event.get("response")):
            if not isinstance(data, dict):
                continue
            if data.get("model") is not None:
                if data["model"] != MODEL:
                    self.model = "mismatch"
                    self.fail("model_mismatch")
                elif self.model is None:
                    self.model = MODEL
            if data.get("reasoning_effort") not in (None, EFFORT):
                self.fail("effort_mismatch")
            reasoning = data.get("reasoning")
            if isinstance(reasoning, dict) and reasoning.get("effort") not in (None, EFFORT):
                self.fail("effort_mismatch")
        kind = event["type"]
        if self.completions:
            self.fail("after_completion")
        if kind in ("error", "response.failed", "turn.failed"):
            if UNAVAILABLE.search(line):
                self.unavailable = True
            if kind == "error" and str(event.get("message")).startswith("Reconnecting... "):
                self.reconnects += 1
                self.note("reconnect", elapsed)
                return
            self.note(kind, elapsed)
            self.fail("turn_failed")
        elif kind == "thread.started":
            if self.thread or self.started:
                self.fail("invalid_thread")
            self.thread = True
            self.note(kind, elapsed)
        elif kind == "turn.started":
            if self.started:
                self.fail("duplicate_turn")
            self.started = True
            self.note(kind, elapsed)
        elif kind in ("item.started", "item.completed"):
            item = event.get("item")
            item_type = item.get("type") if type(item) is dict else None
            if (kind == "item.completed" and item_type == "error"
                    and item.get("severity") == "warning"
                    and str(item.get("message")).startswith("Falling back from WebSockets to HTTPS")):
                self.https = True
                self.note("https_retry", elapsed)
                return
            if not self.started:
                self.fail("missing_start")
            if item_type not in ("agent_message", "reasoning"):
                self.note("unexpected_item", elapsed)
                self.fail("unexpected_tool")
                return
            self.note(kind+"."+item_type, elapsed)
            if item_type == "agent_message" and kind == "item.completed":
                if self.answer is not None or type(item.get("text")) is not str:
                    self.fail("unexpected_message")
                else:
                    self.answer = item["text"]
        elif kind == "turn.completed":
            self.note(kind, elapsed)
            self.completions.append(elapsed)
            if not self.started or self.answer is None or len(self.completions) != 1:
                self.fail("invalid_completion")
            if len(self.completions) == 1:
                try:
                    self.counters = _counts(event.get("usage"))
                except ValueError:
                    self.fail("invalid_usage")
            else:
                self.counters = dict.fromkeys(COUNTERS)
        else:
            self.note("unknown", elapsed)
            self.fail("invalid_event")

    def finalize(self, row, fields, *, timeout=False):
        single = len(self.completions) == 1
        elapsed = self.completions[0] if single else None
        row.update(self.counters, actual_model=self.model, events=self.events,
                   turn_completed_seconds=elapsed,
                   completed_by_360s=single and elapsed <= 360,
                   reconnections=self.reconnects, https_retry=self.https,
                   model_unavailable=self.unavailable)
        if self.unavailable:
            self.fail("model_unavailable")
        if timeout:
            self.fail("timeout")
        elif row.get("exit") != 0:
            self.fail("cli_failed")
        if not single:
            self.fail("missing_completion" if not self.completions else "invalid_completion")
        if self.answer is not None:
            try:
                raw = self.answer
                row["response_characters"] = len(raw)
                row["answer_sha256"] = sha256(raw.encode()).hexdigest()
                if len(raw) > LIMIT:
                    self.fail("oversize_response")
                else:
                    obj = json.loads(raw, object_pairs_hook=_unique)
                    if (type(obj) is not dict or set(obj) != set(fields)
                            or any(type(v) is not str or not v.strip() for v in obj.values())):
                        self.fail("invalid_response")
                    else:
                        for value in obj.values():
                            value.encode("utf8")
            except (ValueError, RecursionError):
                self.fail("invalid_response")
        if self.problems:
            row["problems"] = self.problems
            row["error"] = next((e for e in ("model_mismatch", "model_unavailable",
                                  "effort_mismatch", "unexpected_tool", "timeout")
                                 if e in self.problems), self.problems[0])
        else:
            row["raw"] = self.answer


def _execute(row, exe, prompt, fields, timeout):
    env = {k: v for k, v in os.environ.items() if k.upper() in ENV}
    with TemporaryDirectory() as tmp:
        _save(Path(tmp)/"schema.json", dict(type="object", required=list(fields),
              additionalProperties=False, properties={k: {"type": "string"} for k in fields}))
        version = subprocess.check_output([exe, "--version"], cwd=tmp, env=env, timeout=12,
                                          stderr=subprocess.DEVNULL).strip()
        if not re.fullmatch(rb"codex-cli [a-zA-Z0-9_.+-]{1,64}", version):
            row.update(error="invalid_cli_version", problems=["invalid_cli_version"])
            return
        row["version"] = version.decode("ascii")
        command = [exe, "exec", "--model", MODEL, "-c", 'model_reasoning_effort="ultra"',
                   "--disable", "shell_tool", "--disable", "multi_agent", "--ephemeral",
                   "--ignore-user-config", "--sandbox", "read-only", "--skip-git-repo-check",
                   "--color", "never", "--json", "--output-schema", "schema.json", "-"]
        turn = _Turn()
        start = time.monotonic()
        proc = subprocess.Popen(command, cwd=tmp, env=env, stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        errors = []

        def pipe(stream, role):
            try:
                with stream:
                    if role == "in":
                        stream.write(prompt.encode())
                        return
                    for line in iter(lambda: stream.readline(1 << 20), b""):
                        if role == "out":
                            turn.observe(line, time.monotonic()-start)
                        elif UNAVAILABLE.search(line):
                            turn.unavailable = True
            except Exception:
                errors.append("pipe_"+role)

        workers = [Thread(target=pipe, args=(stream, role), daemon=True)
                   for stream, role in ((proc.stdout, "out"), (proc.stderr, "err"), (proc.stdin, "in"))]
        expired = False
        try:
            for worker in workers:
                worker.start()
            try:
                row["exit"] = proc.wait(timeout=max(0.0, timeout - (time.monotonic()-start)))
            except subprocess.TimeoutExpired:
                expired = True
                proc.kill()
                proc.wait(timeout=10)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=10)
            for worker in workers:
                if worker.ident is not None:
                    worker.join(timeout=5)
                    if worker.is_alive():
                        errors.append("pipe_unclosed")
        for problem in errors:
            turn.fail(problem)
        turn.finalize(row, fields, timeout=expired)


def invoke(path: Path, name: str, prompt: str, fields: tuple[str, ...], *, timeout=720) -> dict:
    """Create one private receipt. Never retry or overwrite an existing reservation."""
    if (type(name) is not str or not name.strip() or type(prompt) is not str or not prompt.strip()
            or type(fields) is not tuple or not fields or any(type(k) is not str or not k.strip()
                                                              for k in fields)
            or len(set(fields)) != len(fields) or type(timeout) not in (int, float)
            or not math.isfinite(timeout) or timeout <= 0):
        raise ValueError("Invalid delivery configuration")
    path = Path(path)
    pending = path.with_suffix(".pending")
    if path == pending or path.exists() or path.is_symlink():
        raise FileExistsError("Existing or invalid receipt")
    start = time.monotonic()
    row = dict(id=name, prompt=prompt, prompt_sha256=sha256(prompt.encode()).hexdigest(),
               requested=MODEL, effort=EFFORT, timeout_limit=timeout, started=_utc(),
               actual_model=None, cost_usd=None, raw=None, error=None, events=[], problems=[],
               reconnections=0, https_retry=False, model_unavailable=False,
               turn_completed_seconds=None, completed_by_360s=False, **dict.fromkeys(COUNTERS))
    _save(pending, row)
    if path.exists() or path.is_symlink():
        raise FileExistsError("Concurrent terminal receipt")
    try:
        exe = os.environ.get("CODEX_APP_RUNTIME_CLI_PATH")
        local = all(os.getenv(k, "local").strip().lower() == "local"
                    for k in ("WEBUI_V2_MODE", "VENUSFACTORY_RUNTIME_MODE"))
        if not local or not exe or not Path(exe).is_absolute() or not Path(exe).is_file():
            row.update(error="desktop_unavailable", problems=["desktop_unavailable"])
        else:
            _execute(row, exe, prompt, fields, timeout)
    except Exception as exc:
        row.update(error="transport_exception", problems=["transport_exception"],
                   exception_type=type(exc).__name__)
    row.update(finished=_utc(), seconds=round(time.monotonic()-start, 6))
    _save(path, row)
    pending.unlink()
    return row
