"""Complete the fixed two-position expansion using the original reader and record projection."""
from collections import Counter
import json
import os
from pathlib import Path
import shutil
import sys
import time

import collect_records as first
from calendar_counts import ROOT, digest, need, pack, source, write

ADDED = tuple(i+j for i in first.GRID for j in (1, 2))
GRID = first.GRID+ADDED
N = 30_000*len(GRID)
LOCK = ROOT/"extension.lock"
LOG = ROOT/"extra_requests.jsonl"
SUMMARY = ROOT/"pooled_collection.json"
STOP = ROOT/"insufficient.json"
FAILED = "795b358ec26e1f283fe5f192fa05c09759c0fe74c147becde2b4dbee766cbace"
FILES = ("EXPANSION.md", "extend_records.py", "test_extend_records.py", "collection.lock",
         "collection.json", "sample_requests.jsonl", "eligibility.json", "eligibility.lock",
         "capacity.json", "insufficient.json", "assignment.lock", "questions.lock", "CAPACITY.md",
         "ANALYSIS.md", "WRITERS.md", "CONTROL.md", "MECHANISMS.md", "capacity.py", "assignment.py")


def fingerprint():
    need(len(ADDED) == 168 and len(set(GRID)) == len(GRID) == 252 and N == 7_560_000)
    need(ADDED == tuple(i for i in range(660, 996) if i % 4 in (1, 2)))
    need(set(GRID).isdisjoint(first.c.PILOT))
    need(digest(STOP.read_bytes()) == FAILED)
    attempt = json.loads(STOP.read_bytes())
    need(attempt["assigned"] == 0 and attempt["alternatives"] == 10)
    for name, label in (("capacity.json", "counts"), ("eligibility.json", "eligibility"),
                        ("assignment.lock", "assignment")):
        need(attempt[label] == digest((ROOT/name).read_bytes()))
    sizes = json.loads((ROOT/"capacity.json").read_bytes())["alternatives"]
    need(len(sizes) == 10 and all(x["counts"]["test"]["n"] < 96 for x in sizes))
    files = {}
    for f in FILES:
        path = ROOT/f
        need(path.resolve() == path)
        files[f] = digest(path.read_bytes())
    return dict(inputs=files, added=list(ADDED), original=list(first.GRID), total=N,
                early=[2010, 2014], late=[2015, 2019], maximum_bytes=source.LIMIT)


def folder():
    value = os.environ.get("VF2_AUDIT_AUX")
    need(value and value.strip() == value)
    p = Path(value)
    need(p.is_absolute() and p.parent.is_dir() and p.resolve() == p and not p.is_symlink())
    need(not p.is_relative_to(ROOT.parents[2]) and not p.is_relative_to(first.PRIVATE))
    return p


def check_protocol():
    need(pack(fingerprint()) == LOCK.read_bytes())
    previous = first.public()
    need(len(previous) == len(first.GRID) == 84)
    return previous


def recover(item):
    if item["part"] in first.GRID:
        return first.recover(item)
    need(item["part"] in ADDED)
    p = source.path(folder(), item["part"])
    raw = p.read_bytes()
    need(digest(raw) == item["projection"])
    return first.unbox(json.loads(raw), item["summary"])


def aggregate(pages):
    need(tuple(r["part"] for r in pages) == GRID)
    years, flow = Counter(), Counter()
    for r in pages:
        s = r["summary"]
        need(s["records"] == sum(s["flow"].values()) == 30_000)
        need(s["flow"].get("projected", 0) == sum(s["by_year"].values()))
        need(all(2010 <= int(k) <= 2019 for k in s["by_year"]))
        need(0 < s["bytes"] < first.CAP)
        years.update(s["by_year"])
        flow.update(s["flow"])
    need(sum(flow.values()) == N and sum(years.values()) == flow["projected"])
    pilot = json.loads(first.c.REPORT.read_bytes())["parts"]
    need(len({r["source"] for r in (*pilot, *pages)}) == len(pilot)+len(GRID))
    return dict(records=N, years=years, flow=flow, ledger=digest(LOG.read_bytes()),
                initial=digest(first.SUMMARY.read_bytes()), protocol=digest(LOCK.read_bytes()),
                sources=digest(pack(pages)))


def public():
    pages = check_protocol()+first.c.progress(LOG, ADDED, None)
    need(SUMMARY.read_bytes() == pack(aggregate(pages)))
    return pages


def scan(pages):
    need(tuple(x["part"] for x in pages) == GRID)
    for k, page in enumerate(pages):
        values = recover(page)
        need(len(values) == page["summary"]["records"] == 30_000)
        for j, row in enumerate(values):
            yield k*30_000+j, row
        del values


def verify_one(page):
    s = page["summary"]
    need(s["records"] == 30_000)
    rows = recover(page)
    with first.calendar():
        need(first.h.projection_check(rows, s) == s["digest"])


def run(key, resume):
    need(key == digest(LOCK.read_bytes()))
    initial = check_protocol()
    need(not SUMMARY.exists() and not SUMMARY.is_symlink())
    need(LOG.exists() == resume and not LOG.is_symlink())
    p = folder()
    if not resume:
        need(not p.exists())
        p.mkdir(mode=0o700)
    need(p.is_dir() and p.resolve() == p)
    done = first.c.progress(LOG, ADDED, p)
    if resume:
        need(0 < len(done) < len(ADDED))
        time.sleep(1.1)
    branch = first.c.environment()
    reader = source.Reader(LOG)
    for i in ADDED[len(done):]:
        need(shutil.disk_usage(p).free >= 1_250_000_000, "free space")
        page = reader.read(i, p, lambda rows: first.project(rows, branch))
        verify_one(page)
        print("verified", i, page["summary"]["records"],
              page["summary"]["flow"].get("projected", 0), flush=True)
    pages = initial+first.c.progress(LOG, ADDED, p)
    write(SUMMARY, aggregate(pages))
    print("verified", len(public()), digest(SUMMARY.read_bytes()))


def main(args):
    if args == ["--plan"]:
        for x in (LOG, SUMMARY, LOCK, ROOT/"assignment.json", ROOT/"sealed.json", ROOT/"writing.lock"):
            need(not x.exists() and not x.is_symlink())
        first.public()
        write(LOCK, fingerprint())
        print("expansion", digest(LOCK.read_bytes()))
    elif args == ["--check"]:
        print("checked", len(public()), digest(SUMMARY.read_bytes()))
    else:
        need(len(args) == 2 and args[0] in ("--begin", "--resume"))
        run(args[1], args[0] == "--resume")


if __name__ == "__main__":
    main(sys.argv[1:])
