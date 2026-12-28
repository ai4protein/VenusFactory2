"""Offline reproduction. Use check.py separately for the workbook unit tests."""

from hashlib import sha256
import json
import sys

import capacity
import resolution
from supplement import HERE, digest, need, pack, save


def rows(name):
    return list(map(json.loads,(HERE/name).read_bytes().splitlines()))


def receipts():
    roster = capacity.load("roster.json")
    layout = capacity.load("structure.json")
    allocation = capacity.load("flow.json")
    separate = capacity.load("verified.json")
    need(layout["sheets"] == 1 and layout["gaps"] == 0)
    need(layout["header_rows"] == 1 and layout["data_rows"] == roster["data_rows"])
    need(layout["max_row"] == layout["data_rows"])
    need(layout["layout"][0]["dimensions"] == [0, layout["data_rows"]+1, 0, 2])
    need(roster["unique"] == allocation["screened"] and roster["invalid"] == 0)
    need(separate["prior_ids"] == allocation["prior_ids"])
    need(separate["compared"] == allocation["queried"])
    need(separate["returned"] == allocation["returned"])
    need(separate["verified"] and separate["groups_pin"] == allocation["groups_pin"])
    need(separate["count"] == capacity.load("capacity.json")["accounting"]["batches"])
    for log in ("layout","roster","structure","retrieval","independent"):
        events = rows(log+".jsonl")
        ok = [r for r in events if r.get("stage")=="supplement" and r["state"]=="received"]
        need(ok and all(r["sha256"] == roster["layout_pin"] for r in ok))
    need(rows("independent.jsonl")[-1]["state"] == "ok")
    source = rows("retrieval.jsonl")
    archive = lambda items: {r["source"]:r["checksum"] for r in items
                             if "source" in r and r["state"]=="received"}
    old = archive(source)
    need(len(old) == 8 and old == archive(rows("independent.jsonl")))
    seen = {r["batch"]:r["response"] for r in source if r.get("stage")=="progress"}
    need(len(seen) == separate["count"])


def manifest():
    base = HERE.parents[2]
    entries = (HERE/"bundle.txt").read_text("ascii").splitlines()
    files = [p for p in HERE.iterdir() if p.suffix in (".py",".json",".jsonl",".txt") and p.is_file()]
    files.extend(base/name for name in entries[1:])
    files.extend(HERE/name for name in ("PLAN.md","FRAME.md","RESOLUTION.md"))
    need(entries[0] == "docs/rsi/screening-frame" and len(entries) == 4)
    need(all(p.is_file() and p.resolve().is_relative_to(base) for p in files))
    return {p.relative_to(base).as_posix():sha256(p.read_bytes()).hexdigest() for p in files}


def verify(create):
    before = manifest()
    receipts()
    capacity.main()
    resolution.main(False)
    need(before == manifest())
    out = HERE/"audit.lock"
    if create:
        save(out,before)
    need(out.read_bytes() == pack(before))
    print(digest(pack(before)))


if __name__ == "__main__":
    need(sys.argv[1:] in ([], ["--create"]))
    verify(bool(sys.argv[1:]))
