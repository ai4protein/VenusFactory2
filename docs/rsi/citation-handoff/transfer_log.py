"""One separately reserved author cohort. No service access during replay."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import json
import math
import os
import re

import handoff_population as layout
import write_rules as original
import batch_log as ledger
from transport import append, digest, need, pack

LIMIT = 1200
COHORTS = {"transfer": 32, "successor": 8}
COUNTS = original.adapter.COUNTS
RUNTIME = "gpt-6.3-astra"
EFFORT = "ultra"


def directory(phase):
    need(phase in COHORTS)
    return layout.ROOT.parents[3] / f"citation-{phase}-receipts"


def header(phase, method):
    return dict(
        method=method,
        model=RUNTIME,
        effort=EFFORT,
        timeout=LIMIT,
        batches=COHORTS[phase],
        size=3,
        format=2,
        experiment=phase,
    )


def complete(row):
    return all(
        row["usage"][k] is not None for k in ("input_tokens", "output_tokens", "total_tokens")
    )


def validate(row, phase):
    need(
        set(row)
        == {
            "case",
            "request",
            "requested",
            "effort",
            "observed_model",
            "observed_effort",
            "deadline",
            "usage",
            "total_source",
            "status",
            "rule",
            "issues",
            "version",
            "reconnections",
            "seconds",
            "cost_usd",
            "receipt_digest",
        }
    )
    need(re.fullmatch(phase + r"-[0-7]-(matched|reassigned|absent)-[1-5]", row["case"]))
    need((phase == "successor") == row["case"].endswith("-5"))
    need(row["deadline"] == LIMIT)
    need(re.fullmatch(r"codex-cli [a-zA-Z0-9_.+-]{1,64}", row["version"]))
    need(math.isfinite(row["seconds"]))
    cost = row["cost_usd"]
    need(cost is None or (type(cost) in (int, float) and math.isfinite(cost) and cost >= 0))
    for key, upper in (
        ("cached_input_tokens", "input_tokens"),
        ("reasoning_output_tokens", "output_tokens"),
    ):
        a, b = row["usage"][key], row["usage"][upper]
        need(a is None or b is None or a <= b)
    return original.validate(row)


def project(meter, job, path):
    name, text, fields, parser = job
    raw = ledger._read(path)
    rec = json.loads(raw)
    meter.verify(rec)
    need(rec["id"] == name and path.name == name + ".json" and rec["prompt"] == text)
    need(rec["prompt_sha256"] == digest(text.encode()))
    need(rec["requested"] == RUNTIME and rec["effort"] == EFFORT and rec["timeout_limit"] == LIMIT)
    need(rec["actual_model"] in (None, RUNTIME) and rec.get("observed_effort") in (None, EFFORT))
    result, status = original.adapter.decode(rec, fields, parser)
    issues = set(rec["problems"])
    if rec["error"] is not None:
        issues.add(rec["error"])
    if not issues:
        need(digest(rec["raw"].encode()) == rec["answer_sha256"])
    counts = {k: rec[k] for k in COUNTS}
    source = "reported" if rec.get("explicit_total") else "summed"
    if counts["total_tokens"] is None:
        source = "unknown"
    original.provenance.check(counts, source)
    return dict(
        case=name,
        rule=result,
        status=status,
        issues=sorted(issues),
        requested=rec["requested"],
        effort=rec["effort"],
        version=rec.get("version"),
        observed_model=rec["actual_model"] is not None,
        deadline=LIMIT,
        observed_effort=rec.get("observed_effort") is not None,
        seconds=rec["seconds"],
        reconnections=rec["reconnections"],
        usage=counts,
        cost_usd=rec.get("cost_usd"),
        total_source=source,
        request=rec["prompt_sha256"],
        receipt_digest=digest(raw),
    )


@contextmanager
def explicit_totals(meter):
    """A single ephemeral CLI driver owns this copy of the event reader."""
    prior = meter.delivery._Turn
    try:
        meter.delivery._Turn = original.provenance.turn_class(meter)
        yield
    finally:
        meter.delivery._Turn = prior


def deliver(meter, job, target):
    name, text, fields, _ = job
    path = target / (name + ".json")
    meter.delivery.invoke(path, name, text, fields, timeout=LIMIT)
    return project(meter, job, path)


def dispatch(tracker, meter, jobs):
    """Record every reservation durably before starting any of the three processes."""
    now = original.adapter.now
    for job in jobs:
        for extension in (".pending", ".json"):
            path = tracker.private / (job[0] + extension)
            need(not path.exists() and not path.is_symlink())
    for name, prompt, *_ in jobs:
        append(
            tracker.attempts,
            dict(event="reserved", name=name, prompt_digest=digest(prompt.encode()), utc=now()),
        )
    errors = []
    rows = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        workers = [pool.submit(deliver, meter, job, tracker.private) for job in jobs]
        for job, worker in zip(jobs, workers, strict=True):
            try:
                row = worker.result()
            except Exception as exc:
                append(
                    tracker.attempts,
                    dict(
                        event="failure",
                        name=job[0],
                        utc=now(),
                        kind=type(exc).__name__,
                        counters="unverified",
                    ),
                )
                errors.append(exc)
                continue
            append(
                tracker.attempts,
                dict(event=row["status"], name=row["case"], utc=now(), digest=digest(pack(row))),
            )
            append(tracker.requests, row)
            print(
                row["case"],
                row["status"],
                row["usage"]["total_tokens"],
                "reconnects",
                row["reconnections"],
                flush=True,
            )
            rows.append(row)
    if errors:
        raise errors[0]
    return rows


class Reservation(ledger.Session):
    """Reuse file locking and whole-batch verification, with a separate header and deadline."""

    def __init__(self, path, method, phase):
        super().__init__(path, method)
        self.phase = phase
        self.header = header(phase, method)

    def send(self, meter, jobs):
        need(self._ready and self._index < self.header["batches"])
        self._ready = False
        jobs = tuple(jobs)
        need(len(jobs) == 3 and all(j[0].startswith(self.phase + "-") for j in jobs))
        descriptions = list(map(ledger._describe, jobs))
        i = self._index
        fresh = i == self._count
        if fresh:
            names = {j["case"] for j in descriptions}
            need(len(names) == 3 and names.isdisjoint(self._names))
            need(self._inspect()[0] == self._head)
            start = dict(batch=i, previous=self._head, jobs=descriptions)
            ledger._create(self.state / f"{i:02}.start", start)
            sent = dispatch(self, meter, jobs)
            head, names, saved = self._inspect(start)
            _, rows, seal = saved[i]
            need(pack(sent) == pack(rows))
        else:
            original_jobs, rows, _ = self._saved[i]
            need(descriptions == original_jobs)
        for job, row in zip(jobs, rows, strict=True):
            path = self.private / (row["case"] + ".json")
            need(pack(project(meter, job, path)) == pack(row))
            validate(row, self.phase)
            self._metered = self._metered and complete(row)
        if fresh:
            for path in (self.requests, self.attempts):
                with path.open("r+b") as stream:
                    os.fsync(stream.fileno())
            ledger._create(self.state / f"{i:02}.done", seal)
            self._head, self._names, self._count = head, names, i + 1
        self._index += 1
        self._ready = True
        return rows

    def finish(self):
        """A terminal chain may be unmetered. It can never be reopened for a new request."""
        need(self._ready and self._index == self._count == self.header["batches"])
        self._ready = False
        need(self._inspect()[0] == self._head)
        record = dict(
            last=self._head,
            method=self.header["method"],
            metered=self._metered,
            phase=self.phase,
            batches=self._count,
        )
        ledger._create(self.state / "complete", record)
        return record
