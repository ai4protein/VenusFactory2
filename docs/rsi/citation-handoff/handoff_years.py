"""Complete-year sampling after the closed 2023 request. No replacement queries."""

from pathlib import Path
import sys
from urllib.error import HTTPError

import handoff_reconcile as original
import history_guard as history
from handoff_population import PRIVATE, ROOT, read_counts, verify_requests
from handoff_index import tag_for, walk
from transport import Client, append, digest, lines, need, pack, stamp, write

BASE = {
    original.EVENTS: "b3a2591ca43f272ea157ddd6cfa3b570b60ffc57382dc3e329cb744912e5f5e2",
    original.PAGES: "e68bc4a0799cc38695e8233bca566e2035cb194dc2d5be65097c5327fd3cdc68",
}
ABORTED = "d5e742eeb47eda53cadbc9852db157daefc3893e8e3cff77bf4e19e945a0110d"
LOCK = ROOT / "years.lock"
EVENTS = ROOT / "year_requests.jsonl"
PAGES = ROOT / "year_pages.jsonl"
FAIL = ROOT / "year_errors.jsonl"
REPORT = ROOT / "years.json"
CACHE = PRIVATE / "index2024"


class Incomplete(Exception):
    """Raised at a single recorded, terminal service failure."""


def termination(events):
    if not events or events[-1]["event"] != "failed":
        return None
    need(len(events) >= 6)
    q = events[-1]["query"]
    need(all(e["query"] != q for e in events[:-6]))
    for i in range(3):
        start, end = events[-6 + 2 * i :][:2]
        need(start["event"] == "start" and end["event"] == "failed")
        need(start["attempt"] == end["attempt"] == i + 1)
        need(start["query"] == end["query"] == q)
        need(
            end["error"] == "HTTPError"
            and type(end.get("status")) is int
            and 500 <= end["status"] < 600
        )
    return q


def verify_ledger(events, pages, stopped):
    records = events
    if stopped:
        need(stopped == termination(events))
        records = events[:-6]
    verify_requests(records, [(p["query"], p["response"]) for p in pages])
    seen = history.strict_events(records)
    need(stopped not in seen and seen == {p["query"] for p in pages})
    return seen | ({stopped} if stopped else set())


def rerun(year, total, page, expected):
    """A truncated year must end at its declared failed request."""
    count = 0
    try:
        for lo, hi in original.grid(year, total):
            count += walk(lo, hi, page)
    except Incomplete as fault:
        if expected is None:
            raise
        need(fault.args == (expected,))
        return False
    need(expected is None and count == total, "annual disagreement")
    return True


def receive(client, lo, hi):
    label, term, suffix, token = tag_for(lo, hi)
    need(lo.year == hi.year == 2024)
    target = CACHE / (label + ".json")
    need(not target.exists() and not target.is_symlink())
    try:
        data = client.get(suffix)
    except HTTPError:
        need(termination(lines(EVENTS)) == token)
        raise Incomplete(token) from None
    try:
        n, fields, bad = original.project(data, term, lo, hi)
    except Exception as exc:
        append(
            FAIL, dict(period=label, utc=stamp(), response=digest(data), issue=type(exc).__name__)
        )
        raise
    if n <= 1000:
        write(target, fields)
    row = dict(
        period=label,
        stamp=stamp(),
        count=n,
        query=token,
        response=digest(data),
        projection=digest(pack(fields)) if n <= 1000 else None,
        withheld=bad,
    )
    append(PAGES, row)
    return row


def flag(items, complete):
    """Keep incomplete years in the graph, independently preserving date indicators."""
    for row in items:
        need(type(row["withheld"]) is bool and "calendar" not in row)
        row["calendar"] = not complete
        row["withheld"] = row["withheld"] or not complete
    return items


def read_set(annual, pages, cache, blocked, cutoff, public, strict_from=0, client=None):
    seen, files = set(), set()
    result, facts = [], {}
    index = 0
    for year, n in annual.items():
        elements, year_files = [], []
        before = index
        closing = cutoff if year == max(annual) else None

        def page(lo, hi):
            nonlocal index
            label, _, _, token = tag_for(lo, hi)
            need(token not in seen and token not in blocked)
            seen.add(token)
            if token == closing:
                need(index == len(pages))
                raise Incomplete(token)
            if index < len(pages):
                row = pages[index]
            else:
                need(client is not None and year == 2024)
                row = receive(client, lo, hi)
                pages.append(row)
            need((row["period"], row["query"]) == (label, token))
            count = row["count"]
            if count <= 1000:
                name = label + ".json"
                files.add(name)
                year_files.append(count)
                need(row["projection"] and len(row["projection"]) == 64)
                if index >= strict_from:
                    need(type(row["withheld"]) is int and 0 <= row["withheld"] <= count)
                if not public:
                    elements.extend(
                        original.read_leaf(row, cache / name, lo, hi, index < strict_from)
                    )
            else:
                need(row["projection"] is None and row.get("withheld") is None)
            index += 1
            return count

        complete = rerun(year, n, page, closing)
        got = sum(year_files)
        need(not complete or n == got)
        if not public:
            need(got == len(elements))
            result.extend(flag(elements, complete))
        facts[str(year)] = dict(covered=got, annual=n, complete=complete, pages=index - before)
    need(index == len(pages))
    if not public:
        need(
            cache.is_dir() and not cache.is_symlink() and {p.name for p in cache.iterdir()} == files
        )
    return facts, result, seen


def base(public):
    for p, h in BASE.items():
        need(not p.is_symlink() and digest(p.read_bytes()) == h)
    need(not original.ISSUES.exists())
    totals = read_counts()
    first = original.prefix()
    later = lines(original.PAGES)
    controls = history.strict_events(lines(original.counts.LOG))
    initial = history.strict_events(lines(original.frame.EVENTS))
    failed = verify_ledger(lines(original.EVENTS), later, ABORTED)
    need(len(initial) == 23 and len(controls) == 7 and len(failed) == 385)
    need(len(initial | controls | failed) == len(initial) + len(controls) + len(failed))
    past = {y: totals[y] for y in range(2018, 2024)}
    gap = tag_for(original.LO, original.HI)[-1]
    facts, items, seen = read_set(
        past, first + later, original.CACHE, controls | {gap}, ABORTED, public, len(first)
    )
    need(seen | {gap} == initial | failed)
    need(facts["2023"] == dict(covered=41166, annual=51358, complete=False, pages=63))
    need(all(facts[str(y)]["complete"] for y in range(2018, 2023)))
    return facts, items, controls | initial | failed


def pins():
    names = (
        Path(__file__),
        ROOT / "YEARS.md",
        ROOT / "test_handoff_years.py",
        ROOT / "TRANSFER.md",
        ROOT / "history_guard.py",
        *BASE,
    )
    return dict(
        reconciliation=original.seal(),
        years=read_counts()[2024],
        files={p.name: digest(p.read_bytes()) for p in names},
    )


def seal():
    need(not LOCK.is_symlink() and pack(pins()) == LOCK.read_bytes())
    return digest(LOCK.read_bytes())


def check(public, access=None):
    need(not FAIL.exists() and (access is None or (not public and access == seal())))
    method = seal()
    early, old_rows, blocked = base(public)
    events, pages = lines(EVENTS), lines(PAGES)
    if access:
        need(not REPORT.exists() and not CACHE.is_symlink())
        CACHE.mkdir(exist_ok=True)
        need(CACHE.resolve() == CACHE.absolute())
        need(not any(x["query"] in blocked for x in events))
        if events and events[-1]["event"] == "failed":
            need(events[-1]["attempt"] == 3)
        else:
            verify_ledger(events, pages, None)
    stopped = termination(events)
    client = Client(EVENTS) if access and not stopped else None
    annual = {2024: read_counts()[2024]}
    try:
        facts, active, current = read_set(
            annual, pages, CACHE, blocked, stopped, public, client=client
        )
    except Incomplete as failure:
        need(access and failure.args == (termination(lines(EVENTS)),))
        stopped = failure.args[0]
        facts, active, current = read_set(annual, lines(PAGES), CACHE, blocked, stopped, public)
    need(verify_ledger(lines(EVENTS), lines(PAGES), stopped) == current)
    need(current.isdisjoint(blocked))
    result = dict(
        years={**early, **facts},
        protocol=method,
        failed_2024=stopped,
        receipts={p.name: digest(p.read_bytes()) for p in (EVENTS, PAGES) if p.exists()},
    )
    need(method == seal())
    if access:
        write(REPORT, result)
    need(REPORT.read_bytes() == pack(result))
    print("calendar", result["years"], flush=True)
    return [*old_rows, *active]


if __name__ == "__main__":
    args = sys.argv[1:]
    if args == ["--freeze"]:
        need(not any(p.exists() for p in (LOCK, FAIL, EVENTS, PAGES, REPORT, CACHE)))
        data, _, _ = base(False)
        write(LOCK, pins())
        print("retained", data, "commitment", seal())
    elif len(args) == 2 and args[0] == "--collect":
        check(False, args[1])
    elif args in (["--check"], ["--public"]):
        rows = check(args == ["--public"])
        if args[0] == "--check":
            print("retained", len(rows), "unavailable", sum(x["withheld"] for x in rows))
    else:
        raise SystemExit("Use --freeze, --collect with digest, --check or --public")
