"""Retrieve only public bibliographic index fields and seal numeric blocks."""
from calendar import monthrange
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
import json
from pathlib import Path
import sys
import traceback

from library import HERE, CATALOG
import access as a
from access import log, need, pack, sha
import intake
import pilot
import sample
import allocation
from volume import QUERY


def store(name, item):
    blob = pack(item)
    with (a.ROOT/name).open("xb") as f:
        f.write(blob)
    return sha(blob)


def interval(year, low, high, label):
    lo, hi = low.isoformat(), high.isoformat()
    q = QUERY.format(year)+f" AND FIRST_PDATE:[{lo} TO {hi}]"
    total = None
    cursor = "*"
    rows = []
    seen = {}
    for j in range(60):
        request = a.url.urlencode(dict(query=q, format="json", resultType="lite",
                                       pageSize=1000, cursorMark=cursor))
        data = json.loads(a.fetch("search?"+request, label+"-"+str(j)))
        count = data["hitCount"]
        need(type(count) is int and 0 <= count <= 60000 and (total is None or count == total))
        total = count
        records = data.get("resultList",{}).get("result",[])
        need(all(v["source"] == "MED" for v in records))
        for v in records:
            row = intake.fields(v,year)
            key = row[0][0]
            need(key.isdecimal() and seen.setdefault(key,row)==row)
            rows.append(row)
        need(len(seen)<=total)
        log("page", stage=label, year=year, page=j, n=len(records), expected=count,
            cumulative=len(rows),distinct=len(seen))
        following = data.get("nextCursorMark")
        if not records or not following or len(seen)==count or following==cursor:
            break
        cursor = following
    if len(seen)<total:
        log("subdivide",stage=label,year=year,start=lo,end=hi,expected=total,
            returned=len(rows),distinct=len(seen))
        need(low<high)
        middle = low+timedelta(days=(high-low).days//2)
        left, n = interval(year,low,middle,"half-l-"+label)
        right, m = interval(year,middle+timedelta(days=1),high,"half-r-"+label)
        need(n+m==total)
        full = {row[0][0]:row for row in left+right}
        need(len(full)==total and all(full.get(k)==v for k,v in seen.items()))
        rows = left+right
    return intake.reconcile(rows,total,label,year),total


def date_filter(rows,lo,hi):
    # Retain all identifiers for joint duplicate checks, but no ordering signal
    # from a reported date outside its original calendar quarter.
    usable = []
    dropped = Counter()
    for row in rows:
        raw = row[3]
        try:
            day = date.fromisoformat(raw)
            valid = (day.isoformat()==raw and lo<=day<=hi)
        except ValueError:
            valid = False
        if not valid:
            dropped["date"] += 1
            row = (*row[:3],"",*row[4:])
        usable.append(row)
    return usable,dropped["date"]


def pages(job):
    stage,year,start,stop = job
    lo = date(year,start,1)
    hi = date(year,stop,monthrange(year,stop)[1])
    rows,total = interval(year,lo,hi,f"{stage}-{year}-{start}")
    need(total>0)
    usable,bad = date_filter(rows,lo,hi)
    print(stage,year,start,len(rows),"date_exclusions",bad,flush=True)
    return usable,dict(period=list(job[1:]),reported=total,returned=len(rows),
                       date_ineligible=bad,digest=sha(pack(sorted(rows))))


def frame(stage,years):
    jobs = [(stage,y,m,m+2) for m in (1,4,7,10) for y in years]
    with ThreadPoolExecutor(max_workers=6) as workers:
        result = list(workers.map(pages,jobs))
    return [v for rows,_ in result for v in rows],[x for _,x in result]


def panels(stages):
    need(tuple(v["year"] for v in stages)==sample.YEARS)
    out = []
    for item in stages:
        n = len(item["rows"])
        year = item["year"]
        support = len(item["calibration"])
        need(item["groups"]==list(range(n)))
        ok = (80<=n<=120 if year==sample.TEST else n==24) and support==12
        out.append(dict(year=year,score=n,support=support,largest=int(n>0),
                        components=n,usable=ok))
    return out


def main(protocol):
    need(sample.pin()==protocol)
    store("collection.lock",dict(pin=protocol))
    log("collection",pin=protocol)
    earlier,first = frame("fit",pilot.YEARS)
    repeat = frame("repeat",pilot.YEARS)[1]
    need(first==repeat)
    records,periods = frame("archive",sample.YEARS)
    records.extend(earlier)
    pool,population = intake.eligible(records)
    need(sum(population["records"].values())==len(records))
    del records,earlier
    rows,stages,audit = allocation.allocate(pool,sample.YEARS,pilot.YEARS)
    del pool
    checks = panels(stages)
    ok = len(rows)>=60 and all(v["usable"] for v in checks)
    print("Capacity",len(rows),checks,flush=True)
    meta = dict(protocol=protocol,search=first+periods,repeated=repeat,population=population,
                allocation=audit,panels=checks,sample_gate=ok)
    if ok:
        groups = list(range(len(rows)))
        support = pilot.support(rows,groups)
        fit = dict(lock=pilot.pin(),rows=rows,groups=groups,results=support)
        meta["pilot"] = store("pilot.json",fit)
        meta["pilot_gate"] = support["advance"]
        print("Fit",support,flush=True)
        if support["advance"]:
            meta["capacity"] = sample.capacity(stages,checks)
            print("Training",meta["capacity"],flush=True)
    need(protocol==sample.pin())
    flow = store("flow.json",meta)
    if meta.get("capacity",{}).get("advance"):
        develop = [store(f"release{i}.json", block) for i,block in enumerate(stages[:-1])]
        test = store("held.json",stages[-1])
        seal = store("split.lock",dict(protocol=protocol,flow=flow,development=develop,held=test))
        log("assigned",seal=seal,advance=True)
        print("Locked",seal,flush=True)
    else:
        log("assigned",flow=flow,advance=False)
        print("No dispatch",flow,flush=True)


if __name__=="__main__":
    # Use a distinct log root in the acquisition process only.
    a.ROOT = Path.cwd().resolve()
    need(a.ROOT!=HERE.parents[2] and HERE.parents[2] not in a.ROOT.parents)
    try:
        main(*sys.argv[1:])
    except BaseException as exc:
        frames = [r.lineno for r in traceback.extract_tb(exc.__traceback__)]
        log("acquisition_error",kind=type(exc).__name__,lines=frames)
        print(type(exc).__name__,frames,flush=True)
        raise SystemExit(1) from None
