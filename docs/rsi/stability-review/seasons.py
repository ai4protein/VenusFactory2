"""Independent historical calendar after the 2025 screen stopped at 25 groups."""
from calendar import monthrange
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
import sys
import traceback

from collect import HERE, store, a, interval, need, log, pack, sha, date_filter, intake, allocate
import collect

YEARS = range(1986,1998)


def pin():
    files = ("SEASONS.md","seasons.py","upgrade.py","forecast.py","assess.py",
             "audit_memory.py","independent_guard.py","check_effects.py")
    return sha(pack(dict(transfer=collect.pin(), code={k:sha((HERE/k).read_bytes()) for k in files})))


def quarter(job):
    year,m = job
    lo = date(year, m, 1)
    hi = date(year, m+2, monthrange(year,m+2)[1])
    rows = interval(lo, hi, f"season-{year}-{m}")
    need(len(rows)>0)
    checked, bad = date_filter(rows, lo, hi)
    missing = sum(r[-1][-1] < 0 for r in rows)
    usable = [r if r[-1][-1] >= 0 else (*r[:3], "", *r[4:]) for r in checked]
    print(year,m,len(rows),"date",bad,"flag",missing,flush=True)
    return usable, dict(year=year, month=m, count=len(rows), bad_dates=bad,
                        missing_flags=missing,digest=sha(pack(sorted(rows))))


def main(expected):
    need(pin() == expected)
    store("collection.lock", dict(pin=expected))
    log("collection",pin=expected)
    jobs = [(y,m) for y in YEARS for m in (1,4,7,10)]
    with ThreadPoolExecutor(max_workers=6) as workers:
        result = list(workers.map(quarter,jobs))
    pool, population = intake.eligible([r for rows,_ in result for r in rows])
    search = [info for _,info in result]
    del result
    need(sum(d["count"] for d in search)==sum(population["records"].values()))
    groups, allocation = allocate(pool,pivot="1992-01-01")
    need(pin() == expected)
    flow = store("flow.json",dict(pin=expected,search=search,population=population,
                                  allocation=allocation))
    print("Allocation",allocation,flush=True)
    if groups:
        dev = store("development.json",{k:v[:12] for k,v in groups.items()})
        test = store("test.json",{k:v[12:] for k,v in groups.items()})
        lock = store("split.lock",dict(flow=flow,development=dev,test=test))
        log("assigned",seal=lock,advance=True)
        print("Split",lock)
    else:
        log("assigned",flow=flow,advance=False)
        print("Capacity failure",flow)


if __name__ == "__main__":
    a.ROOT = Path.cwd().resolve()
    need(HERE.parents[2] not in (a.ROOT,*a.ROOT.parents))
    try:
        main(*sys.argv[1:])
    except BaseException as exc:
        lines = [r.lineno for r in traceback.extract_tb(exc.__traceback__)]
        log("acquisition_error",kind=type(exc).__name__,lines=lines)
        print(type(exc).__name__,lines,flush=True)
        raise SystemExit(1) from None
