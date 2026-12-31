"""Restore a complete prefix after a documented pre-response transport outage."""
from datetime import datetime, timezone
import os
import sys
import extend_records as e
from calendar_counts import ROOT, digest, need, pack, source

STOP = ROOT / "stopped_01.jsonl"
PIN = "9229db7353e6e6b7cbe7ade57c36ce579fd0132260c86d705f1e9f698c0c041a"
PLAN = "d7879d673bd16ca56383b13ca1675713b35b14b700372ff3bc0cb26d7bd31e84"
END = e.ADDED[:45]
ITEM = "pubmed26n0750.xml.gz.md5"


def stamp(row):
    when = datetime.fromisoformat(row["utc"])
    need(when.tzinfo is not None)
    return when


def validate_suffix(prior, tail):
    need(len(tail) == 6 and e.ADDED[45] == 750 and END[-1] == 749)
    need(prior["event"] == "recorded" and prior["part"] == END[-1])
    last = stamp(prior)
    for k in (1, 2, 3):
        start, fail = tail[2*k-2:2*k]
        need(start == dict(item=ITEM, event="start", attempt=k, utc=start["utc"]))
        need(fail == dict(item=ITEM, event="failure", attempt=k, utc=fail["utc"],
                          error="URLError", status=None, stop=(k == 3)))
        need(type(start["attempt"]) is type(fail["attempt"]) is int)
        need(fail["stop"] is (k == 3))
        need(stamp(start) >= last and stamp(fail) >= stamp(start))
        if k > 1:
            need((stamp(start)-last).total_seconds() >= 2**(k-1))
        last = stamp(fail)
    return last


def verified():
    need(digest(e.LOCK.read_bytes()) == PLAN and len(e.check_protocol()) == 84)
    need(digest(STOP.read_bytes()) == PIN)
    rows = source.lines(STOP)
    prefix = rows[:-6]
    last = validate_suffix(prefix[-1], rows[-6:])
    need(tuple(r["part"] for r in prefix if r["event"] == "recorded") == END)
    return prefix, last


def write_prefix():
    prefix, last = verified()
    need(not e.LOG.exists() and not e.LOG.is_symlink())
    for p in (e.SUMMARY, ROOT/"assignment.json", ROOT/"sealed.json", ROOT/"writing.lock"):
        need(not p.exists() and not p.is_symlink())
    cache = e.folder()
    need(set(cache.iterdir()) == {source.path(cache, n) for n in END})
    checks = source.inspect(e.LOG, END, cache, prefix=prefix)
    need(len(checks) == len({row["source"] for row in checks}) == 45)
    raw = b"".join(map(pack, prefix))
    need(STOP.read_bytes().startswith(raw))
    need((datetime.now(timezone.utc)-last).total_seconds() >= 600)
    with e.LOG.open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    need(e.first.c.progress(e.LOG, e.ADDED, cache) == checks)
    print("restored verified boundary", len(checks), digest(raw), "next", e.ADDED[45])


def check_chain():
    prefix, last = verified()
    current = source.lines(e.LOG)
    need(current[:len(prefix)] == prefix and len(current) > len(prefix))
    first = current[len(prefix)]
    need(first["event"] == "start" and first["item"] == ITEM and first["attempt"] == 1)
    need((stamp(first)-last).total_seconds() >= 600)
    parts = e.public()
    need(len(parts) == 252)
    all_events = source.lines(STOP)+current[len(prefix):]
    print("records", len(parts), "attempts in added frame", sum(x["event"] == "start"
          for x in all_events), "failed", sum(x["event"] == "failure" for x in all_events),
          "history", digest(b"".join(map(pack, all_events))))


if __name__ == "__main__":
    need(len(sys.argv) == 3 and sys.argv[2] == PIN)
    if sys.argv[1] == "--prefix":
        write_prefix()
    else:
        need(sys.argv[1] == "--check")
        check_chain()
