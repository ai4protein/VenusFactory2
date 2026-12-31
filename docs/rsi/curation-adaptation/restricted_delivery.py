"""Additional restrictions on the local client after the first six slots.

The original transport is immutable. Keep its per-turn reader, validator,
receipt format, failure handling, timing and maximum duration. Do not retain
diagnostic text, tool results or tool arguments.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import time
from types import SimpleNamespace

import batch_review as first
import history_book as h
from decision_trace import need

DISABLED = ("apps", "plugins", "browser_use", "browser_use_external", "tool_suggest", "view_image",
            "image_generation", "sleep_tool", "multi_agent_v2", "shell_snapshot")
RESTRICTIONS = ("--web-search", "disabled", "--no-subagents", "--no-read-memories",
                *(value for label in DISABLED for value in ("--disable", label)))
COMMAND = (*h.client.COMMAND[:-1], *RESTRICTIONS, "-")
STAMP = h.sha(h.pack(COMMAND))
LABELS = frozenset(("update_plan", "request_user_input", "web_search", "search", "mcp_tool_call",
                    "view_image", "apply_patch", "shell", "exec_command", "write_stdin", "list_mcp_resources",
                    "list_mcp_resource_templates", "image_generation", "tool_search", "sleep", "spawn_agent"))


def describe(raw):
    phase, kind = first.category(raw)
    name = status = "unspecified"
    if phase != "unknown":
        item = json.loads(raw)["item"]
        if type(item) is dict:
            for key in ("name", "tool_name", "tool"):
                label = item.get(key)
                if type(label) is str and label.split(".")[-1] in LABELS:
                    name = label.split(".")[-1]
                    break
            if item.get("status") in ("completed", "failed", "in_progress", "declined", "cancelled"):
                status = item["status"]
    return phase, kind, name, status


def monitor(meter, emit):
    class Strict(meter.MeteredTurn):
        def __init__(self):
            super().__init__()
            self.signals = []

        def observe(self, line, elapsed):
            before = len(self.events)
            super().observe(line, elapsed)
            if len(self.events) > before and self.events[-1][0] == "unexpected_item":
                need("unexpected_tool" in self.problems)
                self.signals.append([self.events[-1][1], *describe(line)])

        def finalize(self, row, fields, *, timeout=False):
            super().finalize(row, fields, timeout=timeout)
            row["rejected_categories"] = self.signals
            for signal in self.signals:
                emit(row["id"], *signal)

    return SimpleNamespace(delivery=RestrictedDelivery(meter.delivery), MeteredTurn=Strict, verify=meter.verify)


def allowed(executable, arguments):
    return h.client.exact(arguments, [executable, *COMMAND])


class RestrictedGate(h.Gate):
    def process(self, exe, args, cwd, env):
        if h.client.exact(args, [self.exe, "--version"]):
            return super().process(exe, args, cwd, env)
        admit = h.client.admit
        admit(exe == self.exe or (sys.platform == "win32" and exe is None))
        admit(env == self.env and cwd and Path(cwd).resolve().parent == self.tmp)
        admit(allowed(self.exe, args) and getattr(self.context, "checked", None) == cwd)
        job = getattr(self.context, "job", None)
        with self.lock:
            admit(job in self.allowed and job not in self.started and len(self.started) < 156)
            admit(self.turns < 150 and len(self.started) >= 6)
            file = h.client.a.plain(Path(cwd) / "schema.json")
            schema = json.loads(file.read_bytes())
            fields = h.w.p.FIELDS
            admit(schema == dict(type="object", required=list(fields), additionalProperties=False,
                                 properties={k: {"type": "string"} for k in fields}))
            self.started.add(job)
            self.turns += 1
            self.context.checked = None

    def probe(self):
        original = super().probe()
        need(original == h.client.a.read(h.PROBE))
        return dict(original, arguments=list(COMMAND))


class RestrictedDelivery:
    """Read stdout event-by-event and drop all stderr except the availability flag."""

    def __init__(self, reader):
        self.reader = reader
        self._unique = reader._unique
        self._counts = reader._counts
        self._Turn = None

    def invoke(self, path, name, prompt, fields, *, timeout):
        d = self.reader
        need(self._Turn is not None and fields == h.w.p.FIELDS and timeout == 1200)
        need(path == h.location() / (name + ".json") and prompt.isascii() and 0 < len(prompt) <= 24000)
        pending = path.with_suffix(".pending")
        h.client.a.clear((path, pending))
        start = time.monotonic()
        row = dict(id=name, prompt=prompt, prompt_sha256=h.sha(prompt.encode()), started=d._utc(),
                   requested=d.MODEL, effort=d.EFFORT, timeout_limit=timeout, actual_model=None,
                   cost_usd=None, raw=None, error=None, events=[], problems=[], reconnections=0,
                   https_retry=False, model_unavailable=False, turn_completed_seconds=None,
                   completed_by_360s=False, client_arguments=STAMP, **dict.fromkeys(d.COUNTERS))
        d._save(pending, row)
        h.client.a.clear((path,))
        try:
            executable = os.environ["CODEX_APP_RUNTIME_CLI_PATH"]
            need(all(os.getenv(label, "local").strip().lower() == "local"
                     for label in ("WEBUI_V2_MODE", "VENUSFACTORY_RUNTIME_MODE")))
            need(Path(executable).is_absolute() and Path(executable).is_file())
            self.execute(row, executable, prompt, fields, timeout)
        except Exception as exc:
            row.update(error="transport_exception", problems=["transport_exception"],
                       exception_type=type(exc).__name__)
        row.update(finished=d._utc(), seconds=round(time.monotonic() - start, 6))
        d._save(path, row)
        pending.unlink()
        return row

    def execute(self, row, exe, prompt, fields, timeout):
        d = self.reader
        env = {k: v for k, v in os.environ.items() if k.upper() in d.ENV}
        with TemporaryDirectory() as tmp:
            d._save(Path(tmp) / "schema.json", dict(type="object", required=list(fields),
                    additionalProperties=False, properties={k: {"type": "string"} for k in fields}))
            version = subprocess.check_output([exe, "--version"], cwd=tmp, env=env, timeout=12,
                                              stderr=subprocess.DEVNULL).strip().decode("ascii")
            if version != h.client.a.read(h.PROBE)["cli"]:
                row.update(error="invalid_cli_version", problems=["invalid_cli_version"])
                return
            row["version"] = version
            turn = self._Turn()
            start = time.monotonic()
            proc = subprocess.Popen([exe, *COMMAND], cwd=tmp, env=env, stdin=subprocess.PIPE,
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
                                turn.observe(line, time.monotonic() - start)
                            elif d.UNAVAILABLE.search(line):
                                turn.unavailable = True
                except Exception:
                    errors.append("pipe_" + role)

            workers = [Thread(target=pipe, args=(stream, role), daemon=True)
                       for stream, role in ((proc.stdout, "out"), (proc.stderr, "err"), (proc.stdin, "in"))]
            expired = False
            try:
                for worker in workers:
                    worker.start()
                try:
                    row["exit"] = proc.wait(timeout=max(0.0, timeout - (time.monotonic() - start)))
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
