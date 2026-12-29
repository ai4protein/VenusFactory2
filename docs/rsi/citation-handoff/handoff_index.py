"""Immutable date intervals and identity projections, without article XML."""
from calendar import isleap
from datetime import date, timedelta
import json
import sys

import handoff_population as counts
from handoff_population import ROOT, PRIOR, PRIVATE, YEARS, expression
from identity import dates, parse
from transport import API, Client, address, append, digest, lines, need, pack, stamp, write

CACHE = PRIVATE / "index"
EVENTS = ROOT / "page_requests.jsonl"
PAGES = ROOT / "index_pages.jsonl"
ISSUES = ROOT / "page_errors.jsonl"
LOCK = ROOT / "index.lock"
SOURCES = (
    ROOT / "IDENTITIES.md",
    ROOT / "handoff_index.py",
    counts.BINDING, counts.LOG, counts.INDEX,
    PRIOR / "identity.py",
)


def windows(year, total):
    day = date(year, 1, 1)
    last = date(year, 12, 31)
    step = max(1, min(10, 740 * (365 + isleap(year)) // max(total, 1)))
    while day <= last:
        end = min(day + timedelta(step - 1), last)
        yield day, end
        day = end + timedelta(1)


def methods():
    totals = counts.read_counts()
    files = {p.relative_to(ROOT.parent).as_posix(): digest(p.read_bytes()) for p in SOURCES}
    return dict(counts=counts.seal(), files=files,
                widths={str(y): len(list(windows(y, totals[y]))) for y in YEARS})


def freeze():
    need(not any(p.exists() for p in (CACHE, LOCK, EVENTS, PAGES, ISSUES)))
    write(LOCK, methods())
    print(seal(), methods()["widths"])


def seal():
    data = LOCK.read_bytes()
    need(pack(methods()) == data)
    return digest(data)


def tag_for(lo, hi):
    term = expression(lo, hi)
    suffix = address(dict(query=term, resultType="lite", format="json", pageSize=1000))
    token = digest((API + suffix).encode())
    return f"{lo}_{hi}", term, suffix, token


def walk(lo, hi, read):
    """Pre-order traversal of requests. Each identifier may appear at several levels."""
    total = read(lo, hi)
    need(type(total) is int and total >= 0)
    if total > 1000:
        children = dates(lo, hi)
        need(sum(walk(a, b, read) for a, b in children) == total, "parent disagrees")
    return total


def request_page(client, lo, hi, label, term, suffix, token, path):
    need(not path.exists() and not path.is_symlink())
    raw = client.get(suffix)
    try:
        count, values = parse(raw, term, lo, hi)
    except Exception as exc:
        append(ISSUES, dict(period=label, utc=stamp(), response=digest(raw), issue=type(exc).__name__))
        raise
    if count <= 1000:
        write(path, values)
    row = dict(period=label, stamp=stamp(), count=count, query=token, response=digest(raw),
               projection=digest(pack(values)) if count <= 1000 else None)
    append(PAGES, row)
    return row


def index(access=None, public=False):
    key = seal()
    need(access is None or (not public and key == access))
    if access:
        for folder in (PRIVATE, CACHE):
            need(not folder.is_symlink())
            folder.mkdir(exist_ok=True)
    if not public:
        need(CACHE.is_dir() and not PRIVATE.is_symlink() and not CACHE.is_symlink())
    totals = counts.read_counts()
    saved = lines(PAGES)
    events = lines(EVENTS)
    completed = {e["query"] for e in events if e["event"] == "ok"}
    need(completed == {r["query"] for r in saved})
    client = Client(EVENTS) if access else None
    seen, retrieved, rows = set(), [], []
    files = set()

    def read(lo, hi):
        label, term, suffix, token = tag_for(lo, hi)
        need(token not in seen)
        seen.add(token)
        path = CACHE / (label + ".json")
        j = len(retrieved)
        if j < len(saved):
            record = saved[j]
        else:
            need(client is not None and token not in completed)
            record = request_page(client, lo, hi, label, term, suffix, token, path)
        need((record["query"], record["period"]) == (token, label))
        retrieved.append((token, record["response"]))
        n = record["count"]
        if n <= 1000:
            files.add(path.name)
            need(isinstance(record["projection"], str) and len(record["projection"]) == 64)
            if not public:
                need(path.is_file() and not path.is_symlink())
                raw = path.read_bytes()
                need(digest(raw) == record["projection"])
                values = json.loads(raw)
                need(len(values) == n and pack(values) == raw)
                rows.extend(values)
        else:
            need(record["projection"] is None)
        return n

    for year, n in totals.items():
        before = len(rows)
        observed = sum(walk(lo, hi, read) for lo, hi in windows(year, n))
        need(observed == n, "annual count changed")
        if not public:
            need(len(rows) - before == observed)
        if access:
            print(year, n, "pages to date", len(retrieved), flush=True)
    counts.verify_requests(lines(EVENTS), retrieved)
    need(len(retrieved) == len(lines(PAGES)) and key == seal())
    if not public:
        need({p.name for p in CACHE.iterdir()} == files)
    return rows


if __name__ == "__main__":
    args = sys.argv[1:]
    if args == ["--freeze"]:
        freeze()
    elif args == ["--public"]:
        index(public=True)
        print("Public schedule and ledger verified")
    elif args == ["--private"]:
        print("Verified identities", len(index()))
    elif len(args) == 2 and args[0] == "--collect":
        print("Collected identities", len(index(args[1])))
    else:
        raise SystemExit("Use --freeze, --public, --private or --collect with the committed digest")
