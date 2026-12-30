"""Plan review roles from structural counts and protected signatures, without words."""
from collections import Counter,defaultdict

from catalogue import need, pack, sha

SALT="review-placement-2026-1"
GROUPS=("proteomics","classes")
ROLES=("audit","delay","held")
WIDTH=(7,5)
LIMIT=5
ENDPOINT=4


def order(reason,*args):
    return sha(pack([SALT,reason,*args]))


def unique(rows):
    journals=defaultdict(list)
    positions=set()
    for r in rows:
        need(set(r)=={"slot","venue","group","titles","contexts","authors","history"})
        need(type(r["slot"]) is int and r["slot"]>=0 and r["slot"] not in positions)
        need(r["venue"] and r["group"] in GROUPS and type(r["history"]) is bool)
        need(r["authors"] and r["authors"]==sorted(set(r["authors"])))
        for name in ("titles","contexts"):
            need(r[name]==sorted(set(r[name])) and all(type(x) is int and x>=0 for x in r[name]))
        need(1<=len(r["contexts"])<=len(r["titles"])<=200 and len(r["titles"])>=12)
        positions.add(r["slot"])
        journals[r["venue"]].append(r)
    authors=set()
    selected=[]
    for j in sorted(journals,key=lambda v:order("venue",v)):
        options=sorted(journals[j],key=lambda r:(-volume(r),order("review",j,r["slot"])))
        for r in options:
            if authors.isdisjoint(r["authors"]):
                selected.append(r)
                authors.update(r["authors"])
                break
    return selected,dict(available=len(rows),components=len(journals),selected=len(selected),
                         author_exclusions=len(journals)-len(selected))


def volume(row):
    return min(len(row["contexts"]),LIMIT)


def fill(available,quota,group,index,role):
    result=[]
    while quota>0:
        if not available:
            return None
        def rank(pos):
            size=volume(available[pos])
            return (int(size>quota),size if size>quota else -size,
                    order("supply",group,index,role,pos))
        k=min(available,key=rank)
        row=available.pop(k)
        taken=min(quota,volume(row))
        result.append([k,taken])
        quota-=taken
    return result


def select(rows,label):
    ordered=sorted(rows,key=lambda r:order("role",label,r["slot"]))
    n=len(ordered)//3
    held=[[r["slot"],min(ENDPOINT,len(r["contexts"]))] for r in ordered[:n]]
    available={r["slot"]:r for r in ordered[n:]}
    batches=[]
    while available:
        working=available.copy()
        series={}
        for role,size in zip(ROLES[:2],WIDTH,strict=True):
            series[role]=fill(working,size,label,len(batches),role)
            if series[role] is None:
                break
        if len(series)!=2 or any(not v for v in series.values()):
            break
        batches.append(series)
        available=working
    return dict(held=held,histories=batches,left=sorted(available))


def examine(series,pool,seen,people,journals):
    report=Counter()
    def role(items,name):
        count=0
        for k,n in items:
            need(type(k) is int and k in pool and type(n) is int and k not in seen)
            row=pool[k]
            need(row["venue"] not in journals and people.isdisjoint(row["authors"]))
            need(1<=n<=min(len(row["contexts"]),ENDPOINT if name=="held" else LIMIT))
            count+=n
            seen.add(k)
            people.update(row["authors"])
            journals.add(row["venue"])
            report[name+"_reviews"]+=1
            report[name+"_prior"]+=int(row["history"])
        report[name+"_contexts"]+=count
        return count
    role(series["held"],"held")
    for item in series["histories"]:
        need(set(item)=={"audit","delay"})
        for name,quota in zip(ROLES[:2],WIDTH,strict=True):
            need(role(item[name],name)==quota)
    need(series["left"]==sorted(set(pool)-seen))
    result=dict(histories=len(series["histories"]),evaluation=len(series["held"]),
                leftover=len(series["left"]),selected=len(pool))
    result.update(report)
    return result


def allocate(items):
    selected,summary=unique(items)
    seen,people,journals=set(),set(),set()
    schedules={}
    facts={}
    for label in GROUPS:
        pool={r["slot"]:r for r in selected if r["group"]==label}
        schedule=select(list(pool.values()),label)
        facts[label]=examine(schedule,pool,seen,people,journals)
        schedules[label]=schedule
    need(len(journals)==len(seen) and len(seen)+sum(x["leftover"] for x in facts.values())==len(selected))
    viable=all(d["histories"]>=2 and d["evaluation"]>=2 for d in facts.values())
    summary.update(strata=facts,used=len(seen),ready=viable,allocation=sha(pack(schedules)))
    return schedules,summary
