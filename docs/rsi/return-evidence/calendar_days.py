"""Select dates and obtain all their MED identifiers without article fields."""
from collections import Counter, defaultdict
from datetime import date
import json
import re
import sys

from archive_client import HERE, SITE, SEED, home, need, order, pack, put, read, request_one, sha, url, verify_log

LOCK = HERE / "calendar.lock"
PUBLIC = HERE / "enumeration.json"
LIMIT = 240
WIDTH = 1000
METHODS = ("QUESTION.md", "CALENDAR.md", "archive_client.py", "calendar_days.py", "test_calendar_days.py")


def dates():
    for year in range(2016, 2026):
        for month in range(1, 13):
            for first, last in ((2, 14), (15, 28)):
                values = [date(year, month, d).isoformat() for d in range(first, last + 1)]
                yield min(values, key=lambda day: order("day", day))


def term(day):
    need(date.fromisoformat(day).isoformat() == day)
    return ('SRC:MED AND LANG:eng AND HAS_ABSTRACT:Y AND PUB_TYPE:"Journal Article" AND '
            '(ABSTRACT:protein OR ABSTRACT:proteins) AND FIRST_PDATE:' + day)


def plan():
    days = list(dates())
    need(len(days) == 240 and days == sorted(set(days)))
    return pack(dict(terms=[sha(url(term(d), "idlist", WIDTH).encode()) for d in days], dates=days,
                     limit=LIMIT, site=SITE, seed=SEED, files={k: sha(read(HERE / k)) for k in METHODS}))


def members(raw, query):
    record = json.loads(raw)
    need(type(record) is dict and "error" not in record and "errMsg" not in record)
    n = record.get("hitCount")
    need(type(n) is int and 0 <= n <= 50000, "record count")
    req = record.get("request", {})
    need(req.get("queryString") == query, "query echo")
    need(req.get("resultType", "").casefold() == "idlist" and req.get("pageSize") == WIDTH, "format")
    rows = record.get("resultList", {}).get("result", [])
    need(type(rows) is list and len(rows) <= WIDTH)
    ids = []
    for row in rows:
        need(row.get("source") == "MED" and set(row).issubset({"source", "id"}), "list metadata")
        number = row.get("id")
        need(type(number) is str and re.fullmatch(r"[1-9][0-9]{0,10}", number))
        ids.append(number)
    need(len(ids) == len(set(ids)) and bool(ids) == bool(n))
    return n, ids, record.get("nextCursorMark")


def lookup(idx, day, folder, online, records, getter=request_one):
    expression = term(day)
    pos, total, all_ids, earlier = "*", None, [], set()
    for k in range(50):
        need(pos not in earlier)
        earlier.add(pos)
        link = url(expression, "idlist", WIDTH, pos)
        data = getter(folder, f"day-{idx:03}-{k:02}", link, online, records)
        n, ids, successor = members(data, expression)
        if total is None:
            total = n
        need(n == total and len(ids) == min(WIDTH, n - len(all_ids)) and set(ids).isdisjoint(all_ids))
        all_ids.extend(ids)
        if n == len(all_ids):
            return all_ids
        need(type(successor) is str and successor and successor not in earlier)
        pos = successor
    raise ValueError("too many pages")


def choose(groups):
    duplicates = Counter(x for day, ids in groups for x in ids)
    pool = defaultdict(list)
    for day, ids in groups:
        need(len(ids) == len(set(ids)))
        pool[day[:7]].extend((number, day) for number in ids if duplicates[number] == 1)
    selected, table = [], {}
    for month, rows in sorted(pool.items()):
        take = sorted(rows, key=lambda z: (order("sample", month, z[0]), z[0]))[:LIMIT]
        selected.extend(take)
        table[month] = dict(available=len(rows), kept=len(take))
    need(len(set(r[0] for r in selected)) == len(selected))
    return selected, table, sum(n > 1 for n in duplicates.values())


def scan(key, online):
    need(read(LOCK, key) == plan())
    folder = home() / "dates"
    if online and not folder.exists():
        folder.mkdir()
    records, pages = [], []
    for j, day in enumerate(dates()):
        ids = lookup(j, day, folder, online, records)
        pages.append((day, ids))
        if j == 0 or (j + 1) % 10 == 0:
            print("day group", j + 1, "attempts", len(records), flush=True)
    verify_log(folder, records)
    selected, report, repeated = choose(pages)
    need(len(report) == 120 and len(selected) <= 28800)
    table = [[date, len(values), sha(pack(values))] for date, values in pages]
    data = pack(selected)
    return data, pack(dict(plan=key, trace=records, repeated=repeated, months=report, coverage=table,
                           available=sum(v["available"] for v in report.values()),
                           kept=len(selected), private=sha(data)))


def run(args):
    need(args and args[0] in ("--plan", "--fetch", "--record", "--check"))
    private = home() / "calendar.json"
    need(args[0] == "--check" or not (private.exists() or PUBLIC.exists()))
    if args[0] == "--plan":
        need(len(args) == 1 and not (home() / "dates").exists())
        print("calendar", put(LOCK, plan()))
        return
    need(len(args) == 2)
    data, result = scan(args[1], args[0] == "--fetch")
    if args[0] != "--fetch":
        put(private, data, args[0] == "--record")
        put(PUBLIC, result, args[0] == "--record")
    status = json.loads(result)
    print("available", status["available"], "selected", status["kept"], "signature", sha(result))


if __name__ == "__main__":
    run(sys.argv[1:])
