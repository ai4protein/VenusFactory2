"""Private turn ledger and restricted projections for the article-indexing study."""
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
import json
import math
import os
import sys

import numpy as np
import writing_schedule as w
from index_inputs import HERE, home, pack, read, sha
from decision_trace import need

OLD = HERE.parent / "adaptive-audit"
sys.path.insert(0, str(OLD))
import local_client as client  # noqa: E402
import request_log as previous  # noqa: E402
from transport import append, lines, write  # noqa: E402

PROBE, PLAN = HERE / "runtime.json", HERE / "writers.lock"
PUBLIC = tuple(HERE / name for name in ("slots.jsonl", "events.jsonl", "programs.json", "usage.json"))
ARCHIVE = HERE / "authoring.lock"
SUPPORT = HERE / "support.lock"
EVENTS = "assignments.jsonl"
SPEC = (
    "CAPACITY.md", "COVERAGE.md", "INTAKE.md", "LIMITS.md", "LINKAGE.md", "PAIRING.md", "PAIRS.md",
    "EXPANSION.md", "ADDITIONAL.md", "COMBINED.md", "identities.lock", "pairing.lock",
    "expanded.lock", "additional.lock", "combined.lock", "additional_history.py", "article_links.py",
    "expanded_history.py", "public_links.py", "screen_index.py", "summary_links.py", "supplement_pool.py",
    "test_additional_history.py", "test_article_links.py", "test_expanded_history.py",
    "test_pairing.py", "test_screen_index.py", "test_supplement_pool.py",
    "STUDY.md", "DECISIONS.md", "ANALYSIS.md", "ANNOTATION.md", "FEEDBACK.md",
    "instructions.md", "PREFLIGHT.md", "DECISION_ERRORS.md", "ACCESS.md",
    "features.lock", "teaching_labels.lock", "decision_trace.py", "shortlists.py", "wave_summary.py",
    "writing_schedule.py", "paired_comparisons.py", "panel_inference.py", "sealed_routes.py",
    "independent_reader.py", "alternative_audit.py", "history_book.py", "issue_turns.py",
    "frozen_panel.py", "assess_panels.py", "release_check.py", "recount.py",
    "simulation.py", "simulation.json", "verify_inference.py", "test_history_book.py", "test_release_check.py",
    "test_independent_reader.py", "test_panel_inference.py", "test_paired_comparisons.py",
    "test_sealed_routes.py", "test_wave_summary.py", "test_shortlists.py", "test_decision_trace.py",
    "test_writing_schedule.py", "test_alternative_audit.py",
)
EXTRA = ("local_client.py", "paper_access.py", "request_log.py", "rank_data.py", "proposal_book.py",
         "teaching.py", "reference_walk.py")
FILES = ("word_shapes_teaching.json", "teaching_labels.json", "word_shapes_groups.json")
UNAVAILABLE = ("word_shapes_endpoints.json", "word_shapes_observations.json",
               "observations_labels.json", "endpoints_labels.json", "raw.xml")
EXPERIMENT = "authors25"
INTERRUPTED = "interrupted_reservation"
COUNTS = tuple(client.adapter.COUNTS)


def utc():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def location():
    return client.a.plain(home() / EXPERIMENT)


def destination(job):
    need(type(job) is w.Job)
    return client.a.plain(location() / (job.key + ".json"))


def authorized():
    training = json.loads(read(HERE / "teaching_labels.lock", w.TEACHING))
    frozen = json.loads(read(HERE / "features.lock", training["features"]))
    docs = set(SPEC) | set(training["files"]) | set(frozen["inputs"])
    files = [*(HERE / n for n in docs), *(OLD / n for n in EXTRA), *client.DEPS]
    code = HERE.parents[2] / "src" / "agent" / "scientist" / "evidence_lab"
    files.extend((code / "audit_policy.py", code / "review_authority.py",
                  HERE.parent / "citation-feedback" / "transport.py"))
    return tuple(sorted(set(files)))


def boundary(inputs, outputs=(), directory=None, process=None, root=None):
    """Deny non-listed files in the study workspace and corpus to the author process."""
    early = home() if root is None else root
    roots = client.a.BASE, early.parent
    allowed = frozenset(map(client.a.plain, inputs))
    saved = frozenset(map(client.a.plain, outputs))

    def audit(event, args):
        if event == "subprocess.Popen":
            if process is None:
                raise PermissionError("no child process")
            return process(*args)
        if event in ("os.system", "os.exec", "os.posix_spawn", "socket.connect", "socket.getaddrinfo"):
            raise PermissionError("no alternate transport")
        if event == "open" and isinstance(args[0], (str, bytes, os.PathLike)):
            raw, _, flags = args
            path = Path(os.path.abspath(os.fsdecode(raw)))
            writing = bool((flags or 0) & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND))
            if path.name.endswith(".keys.json"):
                raise PermissionError("no identity keys")
            if not any(path.is_relative_to(base) for base in roots):
                return
            if path.resolve() != path:
                raise PermissionError("unexpected alias")
            if directory is not None and path.parent == directory and directory.parent == early:
                return
            if path in saved or (not writing and path in allowed):
                return
            raise PermissionError("not part of the current study phase")

    return audit


def protect(files, outputs=(), receipts=False, dispatch=None):
    directory = location() if receipts else None
    sys.addaudithook(boundary(files, outputs, directory, dispatch))
    # Check the hook itself without ever opening a private file.
    for candidate in (home() / "unlisted.synthetic", HERE / "unlisted.synthetic"):
        try:
            with candidate.open("rb"):
                raise RuntimeError("unexpected file access")
        except PermissionError:
            continue
    trial = boundary(files, outputs, directory, dispatch)
    for name in UNAVAILABLE:
        try:
            trial("open", (str(home() / name), "r", os.O_RDONLY))
        except PermissionError:
            continue
        raise RuntimeError("unavailable data in authoring phase")


@contextmanager
def exclusive(path):
    """OS lock with no automatic re-dispatch or stale lock cleanup."""
    with path.open("a+b") as stream:
        stream.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


class Gate(client.Gate):
    def issue(self, meter, item):
        job, text = item
        file = destination(job)
        need(job.key in self.allowed and len(text.encode()) <= w.LIMIT and text.isascii())
        client.a.clear((file, file.with_suffix(".pending")))
        self.context.job = job.key
        try:
            meter.delivery.invoke(file, job.key, text, client.p.FIELDS, timeout=client.book.TIMEOUT)
        finally:
            self.context.job = None


def plan(state, files):
    probe = client.a.read(PROBE)
    previous.setup(probe)
    trial = json.loads(read(HERE / "simulation.json",
                            "a9de018025d595422dfc014424a654d6d21c708bb700e1f13455afbefb273085"))
    need(trial["synthetic_only"] is True and trial["model_calls"] == trial["article_count"] == 0)
    need(trial["cases"] == trial["verified"] == 2712 and trial["choices"] == trial["independent"])
    need(state.index == 0 and w.SLOTS == client.book.SLOTS and w.LIMIT == client.book.INPUT_CAP)
    need(w.p.FIELDS == client.p.FIELDS and w.p.INITIAL.export() == client.p.INITIAL.export())
    need(tuple(w.ARMS) == ('matched', 'displaced', 'withheld'))
    return dict(runtime=sha(read(PROBE)), files=client.a.fixed(files), interpreter=sys.version.split()[0],
                numpy=np.__version__, rehearsal=sha(pack(trial)),
                time_limit=client.book.TIMEOUT, input_limit=w.LIMIT, response_limit=client.book.OUTPUT_CAP,
                model=client.MODEL, effort=client.EFFORT, slots=w.SLOTS, batches=len(state.jobs),
                records=[[job.key for job in jobs] for jobs in state.jobs], training=w.TEACHING,
                fields=list(w.p.FIELDS), arms=list(w.ARMS), first=previous.expected(state.next()),
                fit=sha(pack(state.baseline)), controls=[sha(pack(t.weights)) for t in state.controls])


def locked(key, files):
    record = client.a.read(PLAN, key)
    state = w.Schedule(*w.sources())
    need(pack(plan(state, files)) == pack(record), "authoring commitment changed")
    return state


def incomplete(job, text, key, entry):
    """Account for an unusable opportunity without manufacturing a call or cost."""
    missing = dict.fromkeys(COUNTS)
    return dict(case=job.key, request=sha(text.encode()), status="failed_delivery", rule=None,
                issues=[INTERRUPTED], version=None, requested=client.MODEL, effort=client.EFFORT,
                confirmed_model=False, confirmed_effort=False, seconds=None, usage=missing, source="unknown",
                cost_usd=None, reconnects=None, input_bytes=len(text.encode()), response_chars=None,
                receipt=None, exit_code=None, interruption=sha(pack([key, job.key, entry])),
                pending=entry)


def recover(meter, item, key, allow_gap=False):
    job, text = item
    path = destination(job)
    pending = client.a.plain(path.with_suffix(".pending"))
    entry = sha(read(pending)) if pending.exists() else None
    if not path.exists():
        need(allow_gap, "reserved opportunity has no terminal receipt")
        return incomplete(job, text, key, entry)
    content = read(path)
    receipt = json.loads(content, object_pairs_hook=meter.delivery._unique)
    projected = client.project(meter, receipt, job, text, sha(content))
    return dict(projected, exit_code=receipt.get("exit"), pending=entry, interruption=None)


def validate(row, job, text, key):
    need(set(row) == set(previous.ROWS) | {"exit_code", "pending", "interruption"})
    need(row["pending"] is None or client.a.hexadecimal(row["pending"]))
    need(row["exit_code"] is None or type(row["exit_code"]) is int)
    if row["interruption"] is not None:
        need(pack(row) == pack(incomplete(job, text, key, row["pending"])))
    else:
        previous.verify_row({k: row[k] for k in previous.ROWS}, job, text)
        need(INTERRUPTED not in row["issues"])
        need(row["status"] == "failed_delivery" or row["exit_code"] == 0)


def reservation(state, key, digest):
    return dict(index=state.index, utc=utc(), plan=key, event="reserved",
                executable=digest, cases=previous.expected(state.next()))


def final(start, projections, digest, issued):
    return dict(index=start["index"], utc=utc(), plan=start["plan"], event="terminal",
                executable=digest, started=None if issued is None else sorted(issued),
                responses=[sha(pack(x)) for x in projections])


def reconcile(state, start, end, outcomes, key, exe):
    batch = state.next()
    need(start.keys() == reservation(state, key, exe).keys() and end.keys() == final(start, [], exe, ()).keys())
    need(start["event"] == "reserved" and end["event"] == "terminal")
    need(start["index"] == end["index"] == state.index and start["plan"] == end["plan"] == key)
    need(start["executable"] == end["executable"] == exe and client.a.hexadecimal(exe))
    need(start["cases"] == previous.expected(batch) and len(outcomes) == 3)
    need(end["responses"] == [sha(pack(r)) for r in outcomes])
    t, u = [datetime.fromisoformat(r["utc"]) for r in (start, end)]
    need(t.utcoffset().total_seconds() == u.utcoffset().total_seconds() == 0 and t <= u)
    started = end["started"]
    if started is not None:
        need(started == sorted(set(started)) and set(started) <= {j.key for j, _ in batch})
    for (job, text), row in zip(batch, outcomes, strict=True):
        validate(row, job, text, key)
        if row["status"] != "failed_delivery":
            need(started is None or job.key in started)
    state.accept(outcomes)


def cutoff(rows):
    return any(client.TERMINAL.intersection(r["issues"]) for r in rows)


def total(records):
    result = {}
    missing = {}
    known = {}
    for field in (*COUNTS, "seconds", "reconnects", "cost_usd"):
        values = [row["usage"][field] if field in COUNTS else row[field] for row in records]
        n = values.count(None)
        observed = [x for x in values if x is not None]
        missing[field] = n
        if field in ("seconds", "cost_usd"):
            known[field] = round(math.fsum(observed), 8) if observed else None
        else:
            known[field] = sum(observed) if observed else None
        result[field] = None if n else known[field]
    return dict(n=len(records), totals=result, measured=known, missing=missing,
                errors=Counter(v for x in records for v in x["issues"]),
                confirmed_model=sum(x["confirmed_model"] for x in records),
                confirmed_effort=sum(x["confirmed_effort"] for x in records),
                versions=Counter(x["version"] or "missing" for x in records),
                response_status=Counter(x["status"] for x in records),
                sources=Counter(x["source"] for x in records),
                exits=Counter(str(x["exit_code"]) for x in records))


def account(rows):
    jobs = [j for group in w.batches() for j in group]
    need(len(rows) == len(jobs) == w.SLOTS)
    need([r["case"] for r in rows] == [j.key for j in jobs])
    need(len({r["receipt"] or r["interruption"] for r in rows}) == w.SLOTS)
    named = list(zip(jobs, rows, strict=True))
    by_arm = {a: total([r for j, r in named if j.arm == a]) for a in ("shared", *w.ARMS)}
    by_g = {str(i): total([r for j, r in named if j.generation == i]) for i in range(1, 6)}
    cells = {f"{a}_G{i}": total([r for j, r in named if j.arm == a and j.generation == i])
             for a in w.ARMS for i in range(2, 6)}
    need(all(v["n"] == w.BLOCKS for v in cells.values()))
    return dict(requested=client.MODEL, effort=client.EFFORT, aggregate=total(rows), arms=by_arm,
                revisions=by_g, cells=cells)
