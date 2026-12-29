"""Reconcile a single aborted interval without discarding completed identifiers."""
from datetime import date
import json
from pathlib import Path
import sys

import handoff_index as frame
from handoff_index import CACHE, PRIVATE, ROOT, counts, tag_for, walk, windows
from identity import dates, parse
from transport import Client, append, digest, lines, need, pack, stamp, write

LO, HI = date(2018, 7, 18), date(2018, 7, 26)
EVENTS = ROOT / "continued_requests.jsonl"
PAGES = ROOT / "continued_pages.jsonl"
ISSUES = ROOT / "continued_errors.jsonl"
LOCK = ROOT / "continued.lock"
BASE = {
    frame.ISSUES: "c1df74b1c4abdaca2d2216ffab8393f1fcbf39f2db751da7c47c1d8af03e7c7d",
    frame.PAGES: "97e2b75326e305051c3ff4fa28a773689fc25b414d11517082a8568a427181a4",
    frame.EVENTS: "dd965f96a8bd16165cbe0a5bec443504fd2ad1e4781b9b80622f940cee42c1f0",
}


def prefix():
    for path, fingerprint in BASE.items():
        need(digest(path.read_bytes()) == fingerprint)
    (issue,) = lines(frame.ISSUES)
    label, _, _, token = tag_for(LO, HI)
    need(issue["period"] == label and issue["issue"] == "ValueError")
    accepted = lines(frame.PAGES)
    need(len(accepted) == 22)
    counts.verify_requests(lines(frame.EVENTS), [(r["query"], r["response"]) for r in accepted] +
                           [(token, issue["response"])])
    return accepted


def methods():
    prefix()
    files = [ROOT / "RECONCILE.md", Path(__file__).resolve(), *BASE]
    return dict(original=frame.seal(), files={p.name: digest(p.read_bytes()) for p in files})


def seal():
    data = LOCK.read_bytes()
    need(data == pack(methods()))
    return digest(data)


def grid(year, total):
    for lo, hi in windows(year, total):
        if (lo, hi) == (LO, HI):
            yield from dates(lo, hi)
        else:
            yield lo, hi


def eligible(row, lo, hi):
    return bool(row["date"] and lo <= date.fromisoformat(row["date"]) <= hi)


def project(raw, term, lo, hi):
    n, values = parse(raw, term, date.min, date.max)
    bad = sum(not eligible(r, lo, hi) for r in values) if n <= 1000 else None
    return n, values, bad


def receive(client, lo, hi, path):
    label, term, suffix, token = tag_for(lo, hi)
    need(not path.exists() and not path.is_symlink())
    raw = client.get(suffix)
    try:
        n, values, bad = project(raw, term, lo, hi)
    except Exception as exc:
        append(ISSUES, dict(period=label, utc=stamp(), response=digest(raw), issue=type(exc).__name__))
        raise
    if n <= 1000:
        write(path, values)
    r = dict(period=label, stamp=stamp(), count=n, query=token, response=digest(raw),
             projection=digest(pack(values)) if n <= 1000 else None, withheld=bad)
    append(PAGES, r)
    return r


def read_leaf(r, path, lo, hi, previous=False):
    need(path.is_file() and not path.is_symlink())
    raw = path.read_bytes()
    need(digest(raw) == r["projection"])
    rows = json.loads(raw)
    need(pack(rows) == raw and len(rows) == r["count"])
    bad = sum(not eligible(row, lo, hi) for row in rows)
    if previous:
        need(bad == sum(not row["date"] for row in rows))
    else:
        need(bad == r["withheld"])
    return [dict(row, withheld=not eligible(row, lo, hi)) for row in rows]


def collect(access=None, public=False):
    key = seal()
    need(access is None or (not public and access == key))
    need(not ISSUES.exists())
    if not public:
        need(CACHE.is_dir() and not PRIVATE.is_symlink() and not CACHE.is_symlink())
    totals = counts.read_counts()
    prior = prefix()
    suffix = lines(PAGES)
    saved = prior + suffix
    done = {r["query"] for r in lines(EVENTS) if r["event"] == "ok"}
    need(done == {r["query"] for r in suffix})
    client = Client(EVENTS) if access else None
    seen = {tag_for(LO, HI)[-1]}
    retrieved, rows, files = [], [], set()

    def read(lo, hi):
        label, _, _, token = tag_for(lo, hi)
        need(token not in seen)
        seen.add(token)
        path = CACHE / (label + ".json")
        j = len(retrieved)
        if j < len(saved):
            r = saved[j]
        else:
            need(client is not None and token not in done)
            r = receive(client, lo, hi, path)
        need((r["period"], r["query"]) == (label, token))
        retrieved.append((token, r["response"]))
        n = r["count"]
        if n <= 1000:
            files.add(path.name)
            need(isinstance(r["projection"], str) and len(r["projection"]) == 64)
            if j >= len(prior):
                need(type(r["withheld"]) is int and 0 <= r["withheld"] <= n)
            if not public:
                rows.extend(read_leaf(r, path, lo, hi, j < len(prior)))
        else:
            need(r["projection"] is None and r.get("withheld") is None)
        return n

    for year, n in totals.items():
        before = len(rows)
        got = sum(walk(a, b, read) for a, b in grid(year, n))
        need(got == n, "annual count changed")
        if not public:
            need(len(rows) - before == got)
        if access:
            print(year, n, "requests to date", len(seen), "withheld",
                  sum(r["withheld"] for r in rows), flush=True)
    events = lines(EVENTS)
    need(not {e["query"] for e in lines(frame.EVENTS)}.intersection(e["query"] for e in events))
    counts.verify_requests(events, retrieved[len(prior):])
    need(len(retrieved) == len(prior) + len(lines(PAGES)) and seal() == key)
    if not public:
        need({p.name for p in CACHE.iterdir()} == files)
    return rows


if __name__ == "__main__":
    args = sys.argv[1:]
    if args == ["--freeze"]:
        need(not any(p.exists() for p in (EVENTS, LOCK, PAGES, ISSUES)))
        write(LOCK, methods())
        print("Bound amendment", seal())
    elif args == ["--public"]:
        collect(public=True)
        print("Reconciled schedule and ledgers")
    elif args == ["--private"]:
        values = collect()
        print("Verified", len(values), "withheld", sum(r["withheld"] for r in values))
    elif len(args) == 2 and args[0] == "--collect":
        print("Collected", len(collect(args[1])))
    else:
        raise SystemExit("Use --freeze, --public, --private or --collect with the committed digest")
