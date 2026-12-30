"""Typed slot accounting, independent of access to private messages."""
from collections import Counter
from datetime import datetime
import math

import local_client as c
import paper_access as a
import proposal_book as book
from rank_data import ROOT, digest, need, pack, p

LOG = a.AUTHOR/"batches.jsonl"
PUBLIC = (ROOT/"responses.jsonl", ROOT/"batches.jsonl", ROOT/"drafts.json", ROOT/"usage.json")
PROTOCOL = ("local_client.py", "test_local_client.py", "version_probe.txt", "request_log.py",
            "write_run.py", "writer_review.py", "test_request_log.py", "DELIVERY.md")
SOURCES = (*c.DEPS, *(ROOT/file for file in PROTOCOL))
ROWS = ("case", "request", "receipt", "status", "rule", "issues", "version", "requested",
        "effort", "confirmed_model", "confirmed_effort", "seconds", "usage", "source",
        "cost_usd", "reconnects", "input_bytes", "response_chars")
STATUS = ("valid", "invalid_expression", "failed_delivery")


def environment():
    return [*a.COMMON, *a.EXTRA, *SOURCES, a.TRAIN, a.LAUNCH, *a.phases(a.EARLY)]


def setup(probe):
    need(probe["probes"] == 3 and probe["turns"] == 0)
    need(probe["requested"] == c.MODEL and probe["effort"] == c.EFFORT)
    need(probe["arguments"] == list(c.COMMAND) and probe["schema"] == list(p.FIELDS))
    need(a.hexadecimal(probe["executable"]) and c.VERSION.fullmatch(probe["cli"]))
    need(probe["imported"] == a.fixed(c.DEPS))


def load():
    inputs = a.teaching(a.fp(a.TRAIN))
    ref = book.t.d.Reference(a.numeric("fit", inputs["method"]))
    need(inputs["reference"] == ref.export())
    waves = [book.t.Wave(ref, a.numeric("wave"+str(n), inputs["method"]), n) for n in range(1, 5)]
    need(all(w.support.n == inputs["size"] for w in waves))
    return book.Book(ref, waves)


def contract(x):
    need(x.index == 0)
    setup(a.read(a.LAUNCH))
    return dict(client=a.fp(a.LAUNCH), training=a.fp(a.TRAIN), sources=a.fixed(SOURCES),
                cap=book.INPUT_CAP, output_limit=book.OUTPUT_CAP, timeout=book.TIMEOUT,
                slots=book.SLOTS, batches=len(x.order), group=3, blocks=book.BLOCKS,
                program_fields=list(p.FIELDS), arms=list(book.ARMS),
                keys=[[j.key for j in batch] for batch in x.order],
                first=expected(x.next()))


def locked(key):
    record = a.read(a.WRITING, key)
    state = load()
    need(pack(record) == pack(contract(state)))
    return state


def expected(batch):
    need(len(batch) == 3)
    return [[job.key, digest(text.encode())] for job, text in batch]


def verify_row(row, job, text):
    need(set(row) == set(ROWS))
    need(row["case"] == job.key and a.hexadecimal(row["receipt"]))
    need(row["input_bytes"] == len(text.encode()) and row["input_bytes"] <= book.INPUT_CAP)
    need(row["request"] == digest(text.encode()))
    need((row["requested"], row["effort"]) == (c.MODEL, c.EFFORT))
    need(row["status"] in STATUS)
    need(type(row["confirmed_model"]) is bool and type(row["confirmed_effort"]) is bool)
    need(row["issues"] == sorted(set(row["issues"])))
    need(all(type(q) is str and q.replace("_", "").isalpha() and q.isascii() for q in row["issues"]))
    need((row["status"] == "failed_delivery") == bool(row["issues"]))
    value = row["rule"]
    need((value is not None) == (row["status"] == "valid"))
    if value is not None:
        need(book.decode(value) == value)
    if row["version"] is not None:
        need(c.VERSION.fullmatch(row["version"]))
    if row["status"] != "failed_delivery":
        need(row["version"] is not None and row["response_chars"] is not None)
        need(0 < row["response_chars"] <= book.OUTPUT_CAP)
    for key in ("response_chars", "reconnects"):
        val = row[key]
        need((val is None and key == "response_chars") or (type(val) is int and val >= 0))
    for key in ("seconds", "cost_usd"):
        val = row[key]
        need((key == "cost_usd" and val is None)
             or (type(val) in (int, float) and val >= 0 and math.isfinite(val)))
    u = row["usage"]
    need(set(u) == set(c.adapter.COUNTS))
    need(all(v is None or (type(v) is int and 0 <= v < 2**63) for v in u.values()))
    c.provenance.check(u, row["source"])
    for subset, total in (("cached_input_tokens", "input_tokens"),
                          ("reasoning_output_tokens", "output_tokens"),
                          ("input_tokens", "total_tokens"), ("output_tokens", "total_tokens")):
        need(u[subset] is None or u[total] is None or u[subset] <= u[total])


def verify_batch(n, start, end, targets, rows, key):
    need(set(start) == {"event", "index", "utc", "cases", "executable", "plan"})
    need(set(end) == {"event", "index", "utc", "responses", "executable", "started", "plan"})
    need(start["event"] == "reserved" and end["event"] == "terminal")
    need(a.hexadecimal(key) and start["plan"] == end["plan"] == key)
    need(n == start["index"] == end["index"])
    need(start["cases"] == expected(targets))
    need(len(rows) == 3 and end["responses"] == [digest(pack(r)) for r in rows])
    need(all(a.hexadecimal(record["executable"]) for record in (start, end)))
    times = [datetime.fromisoformat(record["utc"]) for record in (start, end)]
    need(all(t.utcoffset() is not None and t.utcoffset().total_seconds() == 0 for t in times))
    need(times[0] <= times[1])
    need(type(end["started"]) is list and end["started"] == sorted(set(end["started"])))
    need(set(end["started"]) <= {j.key for j, _ in targets})
    for (job, prompt), row in zip(targets, rows, strict=True):
        verify_row(row, job, prompt)
        if row["status"] != "failed_delivery":
            need(job.key in end["started"])


def summarize(rows):
    result = {}
    missing = {}
    for name in c.adapter.COUNTS:
        seq = [r["usage"][name] for r in rows]
        missing[name] = seq.count(None)
        result[name] = None if missing[name] else sum(seq)
    prices = [r["cost_usd"] for r in rows]
    return dict(n=len(rows), statuses={k: sum(r["status"] == k for r in rows) for k in STATUS},
                totals=result, missing=missing, confirmed_model=sum(r["confirmed_model"] for r in rows),
                confirmed_effort=sum(r["confirmed_effort"] for r in rows),
                cost_usd=None if None in prices else sum(prices),
                reconnects=sum(r["reconnects"] for r in rows),
                issues=Counter(q for r in rows for q in r["issues"]),
                sources=Counter(r["source"] for r in rows),
                seconds=round(sum(r["seconds"] for r in rows), 6))


def account(rows, events, probe):
    order = [job for group in book.batches() for job in group]
    need(len(rows) == len({r["receipt"] for r in rows}) == book.SLOTS == 156)
    need([v["case"] for v in rows] == [j.key for j in order] and len(events) == 104)
    by_arm = {arm: summarize([r for r, job in zip(rows, order, strict=True) if arm == job.arm])
              for arm in ("shared", *book.ARMS)}
    by_slot = {str(g): summarize([r for r, job in zip(rows, order, strict=True) if g == job.generation])
               for g in range(1, book.TURNS+1)}
    z = summarize(rows)
    for agg in (by_arm, by_slot):
        need(sum(r["n"] for r in agg.values()) == z["n"])
        for k, total in z["totals"].items():
            if total is not None:
                need(sum(r["totals"][k] for r in agg.values()) == total)
    executable_changes = [i for i, event in enumerate(events) if event["executable"] != probe["executable"]]
    client_changes = [i for i, row in enumerate(rows) if row["version"] != probe["cli"]]
    return dict(overall=z, arms=by_arm, generations=by_slot,
                started=sum(len(r.get("started", ())) for r in events),
                executable_differences=executable_changes, client_differences=client_changes,
                complete_metering=all(z["totals"][k] is not None for k in (
                    "input_tokens", "output_tokens", "total_tokens")))
