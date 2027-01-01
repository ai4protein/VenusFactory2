"""Check redundant article numbers and run the otherwise unchanged enumeration."""
import json
import re
import sys

from archive_client import HERE, home, need, pack, put, read, sha, verify_log
import calendar_days as days

SOURCE = "1202f633cba1e2acc255c91280f6a131a9b6d18efaa0a8b5a658e781022994d3"
FIRST = "574d652181265826e7effd355c2a10717a7ef6cd7be6e48c66ad01dbaeb20c03"
CODE = ("IDENTIFIERS.md", "article_numbers.py", "test_article_numbers.py")
PIN = HERE / "numbers.lock"


def project(data):
    src = json.loads(data)
    rows = src.get("resultList", {}).get("result", [])
    need(isinstance(rows, list))
    for row in rows:
        need(type(row) is dict and set(row) <= {"id", "source", "pmid", "pmcid", "fullTextIdList"})
        need(row.get("source") == "MED" and row.get("id") == row.get("pmid"))
        if "pmcid" in row:
            need(re.fullmatch(r"PMC[1-9][0-9]{0,11}", row["pmcid"]))
        if "fullTextIdList" in row:
            codes = row["fullTextIdList"]
            need(type(codes) is dict and set(codes) == {"fullTextId"})
            values = codes["fullTextId"]
            need(type(values) is list and values and len(set(values)) == len(values))
            need(all(re.fullmatch("[A-Z]{2,12}[0-9]{1,14}", x) for x in values))
            need("pmcid" not in row or row["pmcid"] in values)
        for key in ("pmid", "pmcid", "fullTextIdList"):
            row.pop(key, None)
    return pack(src)


def list_day(idx, day, folder, online, records):
    def checked(*args):
        return project(days.request_one(*args))
    return days.lookup(idx, day, folder, online, records, checked)


def spec():
    need(read(days.LOCK, SOURCE) == days.plan())
    rec = []
    folder = home() / "dates"
    ids = list_day(0, next(days.dates()), folder, False, rec)
    need(len(rec) == 1 and rec[0][1]["sha256"] == FIRST and len(ids) == 455)
    return pack(dict(plan=SOURCE, source=rec, code={f: sha(read(HERE / f)) for f in CODE}))


def run(args):
    private = home() / "calendar.json"
    need(args and args[0] in ("--plan", "--fetch", "--record", "--check"))
    if args[0] != "--check":
        need(not days.PUBLIC.exists() and not private.exists())
    if args[0] == "--plan":
        need(len(args) == 1)
        src = spec()
        verify_log(home() / "dates", json.loads(src)["source"])
        print("number schema", put(PIN, src))
        return
    need(len(args) == 2 and read(PIN, args[1]) == spec())
    folder = home() / "dates"
    trace, pages = [], []
    for index, day in enumerate(days.dates()):
        ids = list_day(index, day, folder, args[0] == "--fetch", trace)
        pages.append((day, ids))
        if index == 0 or (index + 1) % 10 == 0:
            print("day group", index + 1, "attempts", len(trace), flush=True)
    verify_log(folder, trace)
    chosen, counts, repeats = days.choose(pages)
    need(len(counts) == 120 and len(chosen) <= 28800)
    raw = pack(chosen)
    summary = pack(dict(plan=SOURCE, trace=trace, repeated=repeats, months=counts,
                        coverage=[[date, len(values), sha(pack(values))] for date, values in pages],
                        available=sum(v["available"] for v in counts.values()),
                        kept=len(chosen), private=sha(raw)))
    result = dict(json.loads(summary), schema=args[1])
    if args[0] != "--fetch":
        put(private, raw, args[0] == "--record")
        put(days.PUBLIC, pack(result), args[0] == "--record")
    print("available", result["available"], "selected", result["kept"], "signature", sha(pack(result)))


if __name__ == "__main__":
    run(sys.argv[1:])
