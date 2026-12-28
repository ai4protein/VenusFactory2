"""Retrieve public index metadata in memory and retain only anonymous counts."""
from calendar import monthrange
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
import json
from pathlib import Path
import sys
import traceback

from matching import allocate, HERE, ARCHIVE
import access as a
from access import need, log, sha, pack
import intake
from acquire import store, date_filter
from volume import QUERY

YEAR = 2025


def pin():
    files = [(HERE, ("PROTOCOL.md", "matching.py", "collect.py")),
             (ARCHIVE, ("acquire.py", "volume.py", "library.py", "programs.lock")),
             (HERE.parent/"catalog-review", ("intake.py", "access.py"))]
    return sha(pack({p.name+"/"+name: sha((p/name).read_bytes())
                     for p, names in files for name in names}))


def interval(lo, hi, stage):
    year = lo.year
    need(hi.year == year)
    q = QUERY.format(year)+f" AND FIRST_PDATE:[{lo} TO {hi}]"
    cursor, total, seen = "*", None, {}
    rows = []
    for j in range(60):
        args = a.url.urlencode(dict(query=q, format="json", resultType="lite",
                                    pageSize=1000, cursorMark=cursor))
        data = json.loads(a.fetch("search?"+args, stage+"-"+str(j)))
        count = data["hitCount"]
        need(type(count) is int and 0 <= count <= 60000 and total in (None, count))
        total = count
        records = data.get("resultList", {}).get("result", [])
        for record in records:
            need(record["source"] == "MED")
            raw = intake.fields(record, year)
            flag = record.get("isOpenAccess")
            # Mark missing flags for exclusion, retaining the row in deduplication.
            row = (*raw[:-1], (raw[-1], int(flag == "Y") if flag in ("Y", "N") else -1))
            key = row[0][0]
            need(key.isdecimal() and seen.setdefault(key, row) == row)
            rows.append(row)
        log("page", stage=stage, year=year, page=j, n=len(records), expected=count,
            cumulative=len(rows), distinct=len(seen))
        need(len(seen) <= total)
        nxt = data.get("nextCursorMark")
        if not records or len(seen) == total or not nxt or cursor == nxt:
            break
        cursor = nxt
    if len(seen) < total:
        log("subdivide", stage=stage, year=year, expected=total, returned=len(rows),
            distinct=len(seen), start=str(lo), end=str(hi))
        need(lo < hi)
        middle = lo+timedelta(days=(hi-lo).days//2)
        left = interval(lo, middle, "l-"+stage)
        right = interval(middle+timedelta(days=1), hi, "r-"+stage)
        rows = left+right
        all_rows = {r[0][0]: r for r in rows}
        need(len(rows) == len(all_rows) == total and all(all_rows.get(k) == v for k,v in seen.items()))
    return intake.reconcile(rows, total, stage, year)


def month(m):
    lo = date(YEAR, m, 1)
    hi = date(YEAR, m, monthrange(YEAR, m)[1])
    rows = interval(lo, hi, "month-"+str(m))
    need(len(rows) > 0)
    checked, bad = date_filter(rows, lo, hi)
    missing = sum(r[-1][-1] < 0 for r in rows)
    usable = [r if r[-1][-1] >= 0 else (*r[:3], "", *r[4:]) for r in checked]
    print("month", m, len(rows), "bad_dates", bad, "missing_flags", missing, flush=True)
    return usable, dict(month=m, count=len(rows), bad_dates=bad, missing_flags=missing,
                        digest=sha(pack(sorted(rows))))


def main(expected):
    need(pin() == expected)
    store("collection.lock", dict(pin=expected))
    log("collection", pin=expected)
    with ThreadPoolExecutor(max_workers=5) as workers:
        result = list(workers.map(month, range(1, 13)))
    pool, population = intake.eligible([r for rows, _ in result for r in rows])
    search = [info for _, info in result]
    del result
    need(sum(d["count"] for d in search) == sum(population["records"].values()))
    groups, allocation = allocate(pool)
    need(pin() == expected)
    flow = store("flow.json", dict(pin=expected, search=search, population=population,
                                   allocation=allocation))
    print("allocation", allocation, flush=True)
    if groups:
        dev = store("development.json", {k:v[:12] for k,v in groups.items()})
        test = store("test.json", {k:v[12:] for k,v in groups.items()})
        lock = store("split.lock", dict(flow=flow, development=dev, test=test))
        log("assigned", seal=lock, advance=True)
        print("split", lock)
    else:
        log("assigned", flow=flow, advance=False)
        print("Capacity failure", flow)


if __name__ == "__main__":
    a.ROOT = Path.cwd().resolve()
    need(HERE.parents[2] not in (a.ROOT, *a.ROOT.parents))
    try:
        main(*sys.argv[1:])
    except BaseException as exc:
        lines = [r.lineno for r in traceback.extract_tb(exc.__traceback__)]
        log("acquisition_error", kind=type(exc).__name__, lines=lines)
        print(type(exc).__name__, lines, flush=True)
        raise SystemExit(1) from None
