"""Label-blind, journal-disjoint 2026 allocation and support checks."""
from calendar import monthrange
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
import sys
import traceback

from outlets import select

HERE = Path(__file__).resolve().parent
STABILITY = HERE.parent/"stability-review"
sys.path.insert(1,str(STABILITY))
import collect
from collect import a, pack, sha, store, need, log, intake, date_filter
sys.path.insert(0,str(HERE))

YEAR = 2026


def methods():
    return sha(pack(dict(shared=collect.pin(),
                         local={k:sha((HERE/k).read_bytes())
                                for k in ("DESIGN.md","frame.py","outlets.py")})))


def fetch(m):
    lo = date(YEAR,m,1)
    hi = date(YEAR,m,monthrange(YEAR,m)[1])
    rows = collect.interval(lo,hi,"window-"+str(m))
    need(len(rows)>0)
    checked,bad = date_filter(rows,lo,hi)
    unusable = sum(r[-1][-1]<0 for r in rows)
    eligible = [r if r[-1][-1]>=0 else (*r[:3],"",*r[4:]) for r in checked]
    print("month",m,len(rows),"date",bad,"flag",unusable,flush=True)
    return eligible,dict(month=m,records=len(rows),date=bad,missing=unusable,
                         digest=sha(pack(sorted(rows))))


def cost(p,k):
    return k*(120-p)**2+(3-k)*p*p


def diagnostic(row):
    x,y,t,z = row
    r,c,q = 24*(x+1),15*(x+y+1),24*(y+1)
    b = q if cost(q,t)<cost(c,t) else c
    return cost(b,t)>cost(r,t), cost(b,z)-cost(r,z)


def coverage(rows):
    need(len(rows)==36)
    report = Counter(beneficial=0,harmful=0,missed=0,wrong=0,tie=0,exposed=0)
    for i in (0,12,24):
        mistakes = set()
        for j,row in enumerate(rows[i:i+12]):
            restored,gain = diagnostic(row)
            report["beneficial" if gain>0 else "harmful" if gain<0 else "tie"] += 1
            if j>=6 and restored in mistakes:
                report["exposed"] += 1
            if (restored and gain<0) or (not restored and gain>0):
                report["wrong" if restored else "missed"] += 1
                if j<6:
                    mistakes.add(restored)
    return dict(report)


def gate(development):
    need(len(development)==4)
    waves = [coverage(block["train"]) for block in development]
    def recurrent(key):
        return any(a[key] and b[key] for a,b in zip(waves,waves[1:]))
    checks = dict(signs=sum(min(v["beneficial"],v["harmful"])>=5 for v in waves)>=3,
                  exposure=sum(v["exposed"]>=4 for v in waves)>=3,
                  missed=recurrent("missed"),wrong=recurrent("wrong"))
    return dict(waves=waves,checks=checks,advance=all(checks.values()))


def allocation(rows):
    n = len(rows)
    plan = dict(selected=n,capacity=n>=720)
    if n<720:
        return plan,[],{}
    develop = []
    for i in range(0,240,60):
        title = [r[0] for r in rows[i:i+60]]
        develop.append(dict(train=title[:36],approval=title[36:]))
    plan["opportunity"] = gate(develop)
    per = min(64,(n-240)//24)
    plan.update(groups=per,remainder=n-240-24*per)
    if not plan["opportunity"]["advance"]:
        return plan,[],{}
    held = {k:[] for k in ("title","access")}
    for j in range(per):
        for p,key in enumerate(held):
            start = 240+24*j+12*p
            held[key].append([r[p] for r in rows[start:start+12]])
    return plan,develop,held


def acquire(signature):
    need(methods()==signature)
    store("acquisition.lock",dict(pin=signature))
    log("collection",pin=signature)
    with ThreadPoolExecutor(max_workers=5) as workers:
        months = list(workers.map(fetch,range(1,13)))
    pool,population = intake.eligible([r for items,_ in months for r in items])
    population["months"] = [stats for _,stats in months]
    need(sum(x["records"] for x in population["months"])==sum(population["records"].values()))
    del months
    rows,audit = select(pool)
    del pool
    plan,dev,held = allocation(rows)
    need(methods()==signature)
    print("Allocation",audit,plan,flush=True)
    fingerprint = store("flow.json",dict(pin=signature,population=population,
                                         assignment=audit,plan=plan))
    if not dev:
        log("assigned",advance=False,flow=fingerprint)
        print("Stop",fingerprint)
        return
    stages = [{k:store(k+str(i)+".json",v) for k,v in block.items()}
              for i,block in enumerate(dev,1)]
    test = store("held.json",held)
    sealed = store("split.lock",dict(flow=fingerprint,release=stages,held=test))
    log("assigned",advance=True,seal=sealed)
    print("Split",sealed)


if __name__=="__main__":
    a.ROOT = Path.cwd().resolve()
    need(HERE.parents[2] not in (a.ROOT,*a.ROOT.parents))
    try:
        acquire(*sys.argv[1:])
    except BaseException as exc:
        lines = [r.lineno for r in traceback.extract_tb(exc.__traceback__)]
        log("acquisition_error",kind=type(exc).__name__,lines=lines)
        print(type(exc).__name__,lines,flush=True)
        raise SystemExit(1) from None
