"""Single-pass NLM collection. No ranking, question selection or model calls."""
import base64
from contextlib import contextmanager
from collections import Counter
import json
import re
import shutil
import sys
import time
import zlib

import calendar_counts as c
from calendar_counts import ROOT, PRIVATE, digest, h, need, pack, source, write

GRID = tuple(range(660, 993, 4))
FIRST, LAST = 2010, 2019
LOCK = ROOT / "collection.lock"
LOG = ROOT / "sample_requests.jsonl"
SUMMARY = ROOT / "collection.json"
CAP = 110 << 20
FIELDS = ("SAMPLE.md", "calendar_counts.py", "PILOT.md", "pilot_requests.jsonl",
          "calendar.json", "collect_records.py", "test_collection.py")


@contextmanager
def calendar():
    a, b = h.FIRST, h.LAST
    try:
        h.FIRST, h.LAST = FIRST, LAST
        yield
    finally:
        h.FIRST, h.LAST = a, b


def fingerprint():
    c.review()
    branch = c.environment()
    need(len(branch) == 3851)
    need(len(set(GRID)) == len(GRID) == 84 and not set(GRID).intersection(c.PILOT))
    need(min(GRID) > 557 and all(n % 4 == 0 for n in GRID))
    sources = {}
    for name in FIELDS:
        p = ROOT / name
        need(p.resolve() == p and p.is_file())
        sources[name] = digest(p.read_bytes())
    return dict(parts=list(GRID), first=FIRST, last=LAST, participants="indexed records",
                units=len(GRID) * 30000, inputs=sources, dependencies=c.PIN,
                subject=h.TREE, compression=2, compressed_limit=source.LIMIT)


def project(records, branch):
    with calendar():
        summary, rows = h.extract(records, branch)
        # Retain a private projection for duplicate screening, including ineligible rows.
        raw = pack(rows)
        need(len(raw) < CAP and rows)
        summary["bytes"] = len(raw)
        summary["digest"] = digest(raw)
        data = base64.b64encode(zlib.compress(raw, level=2)).decode("ascii")
        return summary, {"n": len(rows), "rows": data}


def unbox(box, summary):
    need(set(box) == {"n", "rows"} and box["n"] == summary["records"])
    n = summary["bytes"]
    need(type(n) is int and 0 < n < CAP)
    data = base64.b64decode(box["rows"], validate=True)
    dec = zlib.decompressobj()
    raw = dec.decompress(data, n + 1)
    need(len(raw) == n and dec.eof and not dec.unused_data and not dec.unconsumed_tail)
    need(digest(raw) == summary["digest"])
    rows = json.loads(raw)
    need(len(rows) == box["n"] and all(type(v) is list and len(v) == 7 for v in rows))
    return rows


def recover(page):
    need(page["part"] in GRID)
    path = source.path(PRIVATE / "projection", page["part"])
    raw = path.read_bytes()
    need(digest(raw) == page["projection"])
    return unbox(json.loads(raw), page["summary"])


def aggregate(pages):
    need(tuple(z["part"] for z in pages) == GRID)
    years, reasons = Counter(), Counter()
    size = 0
    for page in pages:
        s = page["summary"]
        need(s["records"] == 30000 and sum(s["flow"].values()) == s["records"])
        need(s["flow"].get("projected", 0) == sum(s["by_year"].values()))
        need(all(FIRST <= int(q) <= LAST for q in s["by_year"]))
        need(re.fullmatch(r"[0-9a-f]{64}", s["digest"]) and 0 < s["bytes"] < CAP)
        size += s["records"]
        years.update(s["by_year"])
        reasons.update(s["flow"])
    need(len({z["source"] for z in pages}) == len(pages))
    pilot = {z["source"] for z in json.loads(c.REPORT.read_bytes())["parts"]}
    need(pilot.isdisjoint(z["source"] for z in pages))
    need(sum(years.values()) == reasons["projected"])
    return dict(records=size, years=years, flow=reasons, ledger=digest(LOG.read_bytes()),
                protocol=digest(LOCK.read_bytes()), sources=digest(pack(pages)))


def public():
    pages = c.progress(LOG, GRID, None)
    report = aggregate(pages)
    need(pack(report) == SUMMARY.read_bytes())
    need(pack(fingerprint()) == LOCK.read_bytes())
    return pages


def run(pin, resume=False):
    need(re.fullmatch("[0-9a-f]{64}", pin))
    need(digest(LOCK.read_bytes()) == pin and pack(fingerprint()) == LOCK.read_bytes())
    need(not SUMMARY.exists() and not SUMMARY.is_symlink())
    folder = c.directory("projection")
    need(LOG.exists() == resume and not LOG.is_symlink())
    existing = c.progress(LOG, GRID, folder)
    if resume:
        need(existing and len(existing) < len(GRID))
        time.sleep(1.1)
    branch = c.environment()
    reader = source.Reader(LOG)
    for i in GRID[len(existing):]:
        need(shutil.disk_usage(PRIVATE).free >= 1_250_000_000, "free space")
        page = reader.read(i, folder, lambda rows: project(rows, branch))
        s = page["summary"]
        need(s["records"] == 30000)
        rows = recover(page)
        with calendar():
            need(h.projection_check(rows, s) == s["digest"])
        del rows
        print("verified", i, s["records"], s["flow"].get("projected", 0), flush=True)
    pages = c.progress(LOG, GRID, folder)
    write(SUMMARY, aggregate(pages))
    print("verified collection", len(public()), digest(SUMMARY.read_bytes()))


def main(args):
    if args == ["--plan"]:
        need(not LOG.exists() and not SUMMARY.exists() and not LOCK.exists())
        write(LOCK, fingerprint())
        print("collection protocol", digest(LOCK.read_bytes()))
    elif args == ["--check"]:
        print("checked collection", len(public()))
    else:
        need(len(args) == 2 and args[0] in ("--begin", "--resume"))
        run(args[1], resume=args[0] == "--resume")


if __name__ == "__main__":
    main(sys.argv[1:])
