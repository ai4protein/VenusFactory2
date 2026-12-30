"""Local, single-turn Codex interface with typed numeric projections and private receipts."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import threading

import paper_access as a
import proposal_book as book
from rank_data import ROOT, digest, need, pack, p

for target in ("decision-updaters", "catalog-review"):
    sys.path.insert(0, str(ROOT.parent / target))
import adapter  # noqa: E402
import provenance  # noqa: E402

MODEL = "gpt-6.3-astra"
EFFORT = "ultra"
COMMAND = (
    "exec", "--model", MODEL, "-c", 'model_reasoning_effort="ultra"',
    "--disable", "shell_tool", "--disable", "multi_agent", "--ephemeral",
    "--ignore-user-config", "--sandbox", "read-only", "--skip-git-repo-check",
    "--color", "never", "--json", "--output-schema", "schema.json", "-",
)
PINS = {
    "catalog-review/adapter.py": "ba5d4944463d5cada8c9dc700b44265d9dcd0e5c4ca880804a57d31594bd279c",
    "decision-updaters/provenance.py": "ba70a485053c87692d31db3ff873dfd85c707e6531b706e5e160e2473b2f2c51",
    **adapter.PINS,
}
DEPS = tuple(ROOT.parent/name for name in PINS) + (ROOT.parent/"catalog-review/access.py",)
VERSION = re.compile(r"codex-cli [a-zA-Z0-9_.+-]{1,64}")
TERMINAL = set(adapter.SERIOUS) | {"explicit_limit", "explicit_denial"}


def runtime():
    need(all(a.fp(ROOT.parent/k) == v for k, v in PINS.items()))
    meter = adapter.runtime()
    need(meter.delivery.MODEL == MODEL and meter.delivery.EFFORT == EFFORT)
    need(meter.delivery.LIMIT == book.OUTPUT_CAP)
    need(tuple(meter.delivery.COUNTERS) == tuple(adapter.COUNTS))
    for module, relative in ((adapter, "catalog-review/adapter.py"),
                             (provenance, "decision-updaters/provenance.py"),
                             (meter, "bibliography-review/metering.py"),
                             (meter.delivery, "version-links/delivery.py")):
        need(Path(module.__file__).resolve() == ROOT.parent/relative)
    return meter


def observed_type(meter):
    class Observed(provenance.turn_class(meter)):
        def observe(self, line, elapsed):
            super().observe(line, elapsed)
            try:
                msg = json.loads(line, object_pairs_hook=meter.delivery._unique)
            except (ValueError, RecursionError):
                return
            if not isinstance(msg, dict) or msg.get("type") not in ("error", "turn.failed", "response.failed"):
                return
            raw = line.lower()
            if re.search(rb"\b429\b|rate.limit.exceeded|usage.limit|insufficient.quota", raw):
                self.fail("explicit_limit")
            if re.search(rb"\b40[13]\b|access.denied|not.authorized|unauthorized|forbidden", raw):
                self.fail("explicit_denial")

        def finalize(self, row, fields, *, timeout=False):
            super().finalize(row, fields, timeout=timeout)
            if self.answer is not None and row.get("raw") is None:
                # Preserve a rejected final answer privately, never hidden reasoning.
                row["rejected_final"] = self.answer
    return Observed


def binary(path):
    need(path.is_absolute() and path.is_file())
    h = sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(2**20), b""):
            h.update(chunk)
    return h.hexdigest()


def exact(args, command):
    if isinstance(args, str):
        return subprocess.list2cmdline(command) == args
    return type(args) in (list, tuple) and list(args) == command


def admit(test):
    if not test:
        raise PermissionError("local client contract")


class Gate:
    def __init__(self, meter):
        for name in ("WEBUI_V2_MODE", "VENUSFACTORY_RUNTIME_MODE"):
            need(os.getenv(name, "local").strip().lower() == "local")
        self.exe = os.environ["CODEX_APP_RUNTIME_CLI_PATH"]
        self.env = {k: v for k, v in os.environ.items() if k.upper() in meter.delivery.ENV}
        self.tmp = Path(tempfile.gettempdir()).resolve()
        self.turns = 0
        self.probes = 0
        self.allowed = set()
        self.started = set()
        self.context = threading.local()
        self.lock = threading.Lock()

    def process(self, exe, args, cwd, env):
        admit(exe == self.exe or (sys.platform == "win32" and exe is None))
        admit(env == self.env and cwd and Path(cwd).resolve().parent == self.tmp)
        if exact(args, [self.exe, "--version"]):
            self.context.checked = cwd
            with self.lock:
                self.probes += 1
            return
        admit(exact(args, [self.exe, *COMMAND]))
        admit(getattr(self.context, "checked", None) == cwd)
        job = getattr(self.context, "job", None)
        with self.lock:
            admit(job in self.allowed and job not in self.started and self.turns < book.SLOTS)
            file = a.plain(Path(cwd)/"schema.json")
            schema = json.loads(file.read_bytes())
            admit(schema == dict(type="object", required=list(p.FIELDS), additionalProperties=False,
                                 properties={k: {"type": "string"} for k in p.FIELDS}))
            self.started.add(job)
            self.turns += 1
            self.context.checked = None

    def version(self, _=None):
        with tempfile.TemporaryDirectory() as tmp:
            v = subprocess.check_output([self.exe, "--version"], cwd=tmp, env=self.env,
                                        timeout=12, stderr=subprocess.DEVNULL)
            s = v.strip().decode("ascii")
            need(VERSION.fullmatch(s))
            return s

    def probe(self):
        need(self.probes == self.turns == 0 and not self.allowed)
        with ThreadPoolExecutor(max_workers=3) as pool:
            values = list(pool.map(self.version, range(3)))
        need(len(set(values)) == 1 and self.probes == 3 and self.turns == 0)
        return dict(cli=values[0], executable=binary(Path(self.exe)), probes=self.probes,
                    turns=self.turns, requested=MODEL, effort=EFFORT, arguments=list(COMMAND),
                    schema=list(p.FIELDS), imported=a.fixed(DEPS))

    def start_batch(self, cases):
        need(len(cases) == len(set(cases)) == 3 and not self.allowed)
        need(set(cases).isdisjoint(self.started))
        self.allowed = set(cases)

    def issue(self, meter, item):
        job, prompt = item
        path = destination(job)
        need(job.key in self.allowed and len(prompt.encode()) <= book.INPUT_CAP)
        need(not path.exists() and not path.with_suffix(".pending").exists())
        self.context.job = job.key
        try:
            meter.delivery.invoke(path, job.key, prompt, p.FIELDS, timeout=book.TIMEOUT)
        finally:
            self.context.job = None


def destination(job):
    need(type(job) is book.Job)
    return a.plain(a.AUTHOR/(job.key+".json"))


def project(meter, row, job, text, receipt):
    meter.verify(row)
    need(row["id"] == job.key and row["prompt"] == text)
    need(row["prompt_sha256"] == digest(text.encode()) and a.hexadecimal(receipt))
    need(row["requested"] == MODEL and row["effort"] == EFFORT)
    need(row["timeout_limit"] == book.TIMEOUT)
    need(math.isfinite(row["seconds"]) and row["seconds"] >= 0)
    problems = set(row["problems"])
    if row["error"] is not None:
        problems.add(row["error"])
    need(all(type(name) is str and re.fullmatch("[a-z_]{1,60}", name) for name in problems))
    if row.get("version") is not None:
        need(VERSION.fullmatch(row["version"]))
    if not problems:
        need(row.get("actual_model") in (None, MODEL))
        need(row.get("observed_effort") in (None, EFFORT))
        need(row.get("version") and row.get("exit") == 0)
        need(digest(row["raw"].encode()) == row["answer_sha256"])
    if "rejected_final" in row:
        need(problems and digest(row["rejected_final"].encode()) == row["answer_sha256"])
    program, status = adapter.decode(row, p.FIELDS, book.decode)
    usage = {k: row[k] for k in adapter.COUNTS}
    via = "reported" if row.get("explicit_total") else "summed"
    if usage["total_tokens"] is None:
        via = "unknown"
    provenance.check(usage, via)
    price = row.get("cost_usd")
    need(price is None or (type(price) in (int, float) and math.isfinite(price) and price >= 0))
    return dict(case=job.key, request=row["prompt_sha256"], receipt=receipt,
                status=status, rule=program, issues=sorted(problems), version=row.get("version"),
                requested=MODEL, effort=EFFORT, confirmed_model=row.get("actual_model") == MODEL,
                confirmed_effort=row.get("observed_effort") == EFFORT, seconds=row["seconds"],
                usage=usage, source=via, cost_usd=price, reconnects=row["reconnections"],
                input_bytes=len(text.encode()), response_chars=row.get("response_characters"))


def recover(meter, item):
    job, prompt = item
    raw = destination(job).read_bytes()
    receipt = json.loads(raw, object_pairs_hook=meter.delivery._unique)
    return project(meter, receipt, job, prompt, digest(raw))
