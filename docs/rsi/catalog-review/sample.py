"""Construct the predeclared cohort. Stages retain only numeric window counts."""
from calendar import monthrange
from datetime import date, timedelta
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import json
import sys
import traceback

import access as a
from access import ROOT, log, need, pack, sha
import intake
from intake import tag, groups
import pilot

QUERY = a.QUERY.replace("OPEN_ACCESS:Y","OPEN_ACCESS:N")
TRAIN = (2011, 2016, 2022)
REVIEW = (2015, 2017, 2023)
TEST = 2024
YEARS = tuple(sorted(TRAIN+REVIEW+(TEST,)))
SUPPORT = 12
SCORE = 24
TEST_SIZE = 120
MIN_TEST = 80
FILES = ("DESIGN.md","PARTITION.md","RECOVERY.md","sample.py",*pilot.FILES)


def pin():
    return sha(pack({k:sha((ROOT/k).read_bytes()) for k in FILES}))


def save(name, value):
    raw = pack(value)
    with (ROOT/name).open("xb") as f:
        f.write(raw)
    return sha(raw)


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
        need(all(v["source"] == "MED" and v.get("isOpenAccess") == "N" for v in records))
        for v in records:
            row = intake.fields(v,year)
            key = row[0][0]
            need(key.isdecimal() and lo<=row[3]<=hi and seen.setdefault(key,row)==row)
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


def pages(job):
    year,start,stop = job
    lo = date(year,start,1)
    hi = date(year,stop,monthrange(year,stop)[1])
    rows,total = interval(year,lo,hi,f"trial-{year}-{start}")
    need(total>0)
    print("period", year,start,stop,len(rows),total,flush=True)
    return rows,dict(period=list(job), reported=total, returned=len(rows), digest=sha(pack(sorted(rows))))


def paired(rows, year):
    # Move whole future pairs only within a shared estimate. No record is fabricated.
    strata = defaultdict(list)
    for i, r in enumerate(rows):
        strata[r[0]].append(i)
    sources = list(range(len(rows)))
    for indices in strata.values():
        order = sorted(indices,key=lambda i:tag("same-estimate-v1", str(year), str(i)))
        for i,j in zip(order,order[1:]+order[:1],strict=True):
            sources[i] = j
    return [row[:2]+rows[j][2:] for row,j in zip(rows,sources,strict=True)]


def exposure(rows, year):
    shifted = paired(rows,year)
    a0, b0 = pilot.evidence(rows), pilot.evidence(shifted)
    def stats(dataset):
        result = Counter()
        for x,t,z in dataset:
            # Total future advantage by observable W0 sign.
            result[x>0,"entry"] += t+z
            result[x>0,t>0] += z
        return result
    return dict(n=len(rows), changed=sum(x!=y for x,y in zip(rows,shifted)),
                trial_flip=sum((x[1]>0)!=(y[1]>0) for x,y in zip(a0,b0)),
                audit_flip=sum((x[2]>0)!=(y[2]>0) for x,y in zip(a0,b0)),
                totals_changed=stats(a0)!=stats(b0))


def assign(earlier, all_records):
    old, _ = intake.journals(earlier)
    used = {(k,x) for j,_ in old for k,x in enumerate(j)}
    teams = set().union(*(c[1] for _,c in old))
    # Drop all identities seen anywhere in the pilot frame before further sampling.
    blocked = {(i,x) for keys,*_ in earlier for i,x in enumerate(keys) if x}
    available = [r for r in all_records if not any((i,x) in blocked for i,x in enumerate(r[0]) if x)]
    pool, flow = intake.eligible(available)
    flow["previous_records"] = len(all_records)-len(available)
    stages = []
    checks = []
    for year in YEARS:
        selected, support_pairs, score_pairs = [], set(), []
        count = Counter()
        for j in sorted(pool, key=lambda j:tag("calendar-split-v1", str(year), *j)):
            series = [r for r in pool[j] if r[0].startswith(str(year)+"-")]
            if len(series)<12:
                continue
            if any((k,x) in used for k,x in enumerate(j)):
                count["previous_outlet"] += 1
                continue
            candidate = intake.extract(series)
            if not candidate:
                count["insufficient_dates_or_teams"] += 1
                continue
            row, pairs = candidate
            if pairs & teams or pairs & support_pairs:
                count["shared_team"] += 1
                continue
            if len(selected) < SUPPORT:
                support_pairs.update(pairs)
            else:
                score_pairs.append(pairs)
            selected.append(row)
            used.update(enumerate(j))
            if len(selected) == SUPPORT+(TEST_SIZE if year==TEST else SCORE):
                break
        teams.update(support_pairs)
        for pairs in score_pairs:
            teams.update(pairs)
        roots = groups(score_pairs)
        n = len(roots)
        ok = (n >= MIN_TEST and len(set(roots))>=60 if year==TEST else
              n == SCORE and len(set(roots))>=18)
        ok = bool(ok and max(Counter(roots).values())*5<=n)
        checks.append(dict(year=year, score=n, support=min(SUPPORT,len(selected)),
                           components=len(set(roots)), largest=max(Counter(roots).values(),default=0),
                           exclusions=dict(count), usable=ok))
        stages.append(dict(year=year, calibration=selected[:SUPPORT], rows=selected[SUPPORT:], groups=roots))
    return flow, checks, stages


def capacity(stages, checks):
    trains = [v for v in stages if v["year"] in TRAIN]
    stats = [exposure(v["rows"],v["year"]) for v in trains]
    rows = [r for v in trains for r in v["rows"]]
    movement = Counter((t>0,z>0) for _,t,z in pilot.evidence(rows))
    matrix = [[movement[i,j] for j in (False,True)] for i in (False,True)]
    gates = dict(samples=all(v["usable"] for v in checks), transitions=min(map(min,matrix))>=6,
                 displacement=2*sum(s["changed"] for s in stats)>=len(rows),
                 both_stages=all(5*sum(s[k] for s in stats)>=len(rows) for k in ("trial_flip","audit_flip")),
                 effective=all(s["totals_changed"] for s in stats))
    return dict(advance=all(gates.values()), checks=gates, training=stats, transitions=matrix)


def main(pilot_pin, protocol):
    raw = (ROOT/"pilot.json").read_bytes()
    need(pin()==protocol and sha(raw)==pilot_pin)
    old = json.loads(raw)
    need(old["lock"]==pilot.pin() and old["results"]["advance"])
    save("collection.lock",dict(pin=protocol,pilot=pilot_pin))
    log("collection",pin=protocol,pilot=pilot_pin)
    earlier, initial = intake.frame(pilot.YEARS,"exclude")
    need(old["frame"]==initial)
    jobs = [(y,m,m+2) for m in (1,4,7,10) for y in YEARS]
    with ThreadPoolExecutor(max_workers=6) as workers:
        values = list(workers.map(pages,jobs))
    records = [r for section,_ in values for r in section]
    flow, checks, stages = assign(earlier, records)
    verdict = capacity(stages,checks)
    need(pin()==protocol)
    inventory = dict(search=[meta for _,meta in values],population=flow,panels=checks,
                     capacity=verdict,protocol=protocol,pilot=pilot_pin)
    summary = save("flow.json",inventory)
    develop = [save("release"+str(i)+".json", block) for i, block in enumerate(stages[:-1])]
    test = save("held.json",stages[-1])
    seal = save("split.lock",dict(protocol=protocol,flow=summary,development=develop,held=test))
    log("assigned",seal=seal,advance=verdict["advance"])
    print("seal",seal,"counts",[(v["year"],v["score"],v["components"]) for v in checks],verdict,flush=True)


if __name__ == "__main__":
    try:
        main(*sys.argv[1:])
    except BaseException as exc:
        frames = [r.lineno for r in traceback.extract_tb(exc.__traceback__)]
        log("acquisition_error",kind=type(exc).__name__,lines=frames)
        print(type(exc).__name__,frames)
        raise SystemExit(1) from None
