"""Replay validated Lite pages from disk, or issue a bounded acquisition once."""
from calendar import monthrange
from collections import Counter
import sys

import availability as a
from availability import HERE, YEARS, document, home, http, need, pack, put, read, sha

PRIOR = "8fdd2d6bf8d60db184d5c730a99adbfb205d4960ebee23d8a93592d6ad883b44"
WIDTH, DEPTH, LIMIT = 1000, 6, 200
LOCK = HERE / "pages.lock"
RESULT = HERE / "collection.json"


def intervals():
    for year in YEARS:
        for month in range(1, 13):
            for first, last in ((1, 10), (11, 20), (21, monthrange(year, month)[1])):
                prefix = f"{year}-{month:02}-"
                yield prefix + f"{first:02}", prefix + f"{last:02}"


def term(start, end):
    return a.SOURCE + f"[{start} TO {end}]"


def plan():
    census = document(a.OUTPUT, PRIOR)
    need(read(a.SPEC, census["spec"]) == a.config())
    paths = {p: sha(read(HERE / p)) for p in ("ALLOCATION.md", "pages.py", "test_pages.py")}
    dates = list(intervals())
    need(len(dates) == 108)
    return pack(dict(previous=PRIOR, width=WIDTH, max_depth=DEPTH, limit=LIMIT, files=paths,
                     first=[sha(a.address(term(*d), WIDTH).encode("ascii")) for d in dates]))


def count_pages(index, query, get, record, budget):
    """An interval is complete only after receiving the exact number of expected rows."""
    cursor, seen, remaining = "*", set(), None
    for page in range(1, DEPTH+1):
        need(len(record) < budget and cursor and cursor not in seen, "page limit or repeated cursor")
        seen.add(cursor)
        uri = a.address(query, WIDTH, cursor)
        label = f"set-{index:03}-{page:02}"
        raw = get(label, uri)
        count, rows, after = a.validate(raw, query, WIDTH)
        if remaining is None:
            total = remaining = count
        need(count == total and len(rows) == min(remaining, WIDTH), "inconsistent page size")
        need(count <= WIDTH*DEPTH, "interval exceeds limit")
        record.append([label, len(rows), sha(raw)])
        yield rows
        remaining -= len(rows)
        if remaining == 0:
            return
        need(type(after) is str and after and after.isascii(), "missing next cursor")
        cursor = after
    raise ValueError("incomplete interval")


def coverage(directory, live):
    trace, table = [], []
    years = Counter()
    seen = set()

    def get(label, uri):
        return http.request_one(directory, label, uri, live, trace)

    for i, (start, end) in enumerate(intervals()):
        for rows in count_pages(i, term(start, end), get, table, LIMIT):
            years[start[:4]] += len(rows)
            seen.update(r["id"] for r in rows)
        if (i+1) % 9 == 0:
            print("intervals", i+1, "pages", len(table), "rows", sum(years.values()), flush=True)
    http.verify_log(directory, trace)
    return dict(years=years, rows=sum(years.values()), distinct=len(seen), pages=table, trace=trace)


def check_probes(census):
    receipts = []
    directory = home() / "capacity"
    rows = []
    for i, year in enumerate(YEARS):
        query = a.span(year)
        raw = http.request_one(directory, f"set-{i:03}-01", a.address(query, 1), False, receipts)
        n, found, _ = a.validate(raw, query, 1)
        need(len(found) == 1 and n == census["census"][str(year)]["available"])
        rows.extend(found)
    http.verify_log(directory, receipts)
    need(pack(receipts) == pack(census["requests"]))
    return rows


def read_pages(report):
    """Iterate verified study rows. Does not request any new data."""
    need(report["spec"] and read(LOCK, report["spec"]) == plan())
    checks, receipts = [], []
    folder = home() / "pages"

    def get(label, uri):
        return http.request_one(folder, label, uri, False, receipts)

    for i, times in enumerate(intervals()):
        for page in count_pages(i, term(*times), get, checks, LIMIT):
            for row in page:
                yield times, row
    need(checks == report["pages"] and pack(receipts) == pack(report["trace"]))
    http.verify_log(folder, receipts)


def run(args):
    directory = home() / "pages"
    if args == ["--plan"]:
        need(not directory.exists() and not RESULT.exists())
        print("plan", put(LOCK, plan()))
        return
    need(len(args) == 2 and args[0] in ("--check", "--receive"))
    live = args[0] == "--receive"
    key = args[1]
    need(read(LOCK, key) == plan())
    check_probes(document(a.OUTPUT, PRIOR))
    if live:
        need(not RESULT.exists())
        directory.mkdir(mode=0o700, exist_ok=True)
    report = dict(spec=key, **coverage(directory, live))
    need(len(report["pages"]) >= 108)
    print("yearly", dict(report["years"]), "unique", report["distinct"])
    print("attempts", len(report["trace"]), "pages", len(report["pages"]))
    print("coverage", put(RESULT, pack(report), live))


if __name__ == "__main__":
    run(sys.argv[1:])
