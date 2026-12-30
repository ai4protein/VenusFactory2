"""Match a fresh review search to the complete earlier citation inventory."""
from collections import Counter
from datetime import date, datetime
import json
from pathlib import Path
import re
import sys

import catalogue as c
from catalogue import HERE, PRIVATE, need, pack, new, read, sha

OLD = HERE.parent / "citation-feedback"
sys.path.insert(0, str(OLD))
import identity as old  # noqa: E402
import screen  # noqa: E402
from legacy import offline  # noqa: E402

CALENDAR = "1feaf503b4f4416635b5cf379598401e35f3adebad69bdf74b5c032c8cdd2067"
PRIOR = "b61ec7c65a805373f9c48e20dad8b072b074c89f9c32ba7f22dce6d4edbc5418"
PAST = ("identity.py","inventory.py","transport.py","screen.py","legacy.py","additional.py",
        "inventory.jsonl","counts.jsonl","search.jsonl","pages.jsonl","screening.json")
SOURCES = ("calendar.lock","calendar.json","calendar.jsonl","frame.py","test_frame.py","FRAME.md")
FIELDS = ("i","c","d","t","ascii")
STATES = ("incomplete","duplicate","earlier","retained")
LOCK = HERE/"frame.lock"
TRACE = HERE/"frame.jsonl"
REPORT = HERE/"frame.json"
FOLDER = PRIVATE/"frame"
WIDTH = 1000


def method():
    c.verify(CALENDAR)
    need(json.loads(read(OLD/"screening.json"))["population"]==PRIOR)
    return dict(files=c.hashes(SOURCES),previous={k:sha(read(OLD/k)) for k in PAST},
                calendar=CALENDAR,prior=PRIOR,order=list(c.YEARS),width=WIDTH,
                fields=list(FIELDS),exclusions=list(STATES))


def historical():
    sys.addaudithook(offline)
    rows=old.roster(online=False)
    need(len(rows)==100197 and sha(pack(rows))==PRIOR)
    return rows


def counts():
    return {int(k):n for k,n in json.loads(read(HERE/"calendar.json"))["counts"].items()}


def parse(raw,year,n,index,cursor):
    obj=json.loads(raw)
    req=obj["request"]
    need(not obj.get("errorMessage") and req["queryString"]==c.QUERY.format(year))
    need(req["resultType"].lower()=="lite" and int(req["pageSize"])==WIDTH)
    need(req.get("cursorMark",cursor)==cursor)
    need(type(obj["hitCount"]) is int and obj["hitCount"]==n)
    start=index*WIDTH
    items=obj["resultList"]["result"]
    need(len(items)==min(n-start,WIDTH) and len(items)>0)
    rows=[old.project(x,date(year,1,1),date(year,12,31)) for x in items]
    after=obj.get("nextCursorMark") if n>start+len(rows) else None
    if n>start+len(rows):
        need(isinstance(after,str) and 0<len(after)<=2048 and after!=cursor)
    return dict(series=year,page=index,next=after,records=rows,response=sha(raw),
                request=sha((c.API+c.search(year,cursor)).encode()))


def pages():
    for year,n in sorted(counts().items()):
        for index in range((n+WIDTH-1)//WIDTH):
            yield year,index,n


def slot(year,index):
    return f"frame-{year}-{index}"


def path(year,index):
    return FOLDER/(slot(year,index)+".json")


def project(s,year,n,index,cursor):
    key=slot(year,index)
    target=path(year,index)
    need(not target.exists())
    raw=s.obtain(c.search(year,cursor),key,limit=16*1024**2)
    obj=parse(raw,year,n,index,cursor)
    new(target,obj)
    s.note("projection",slot=key,records=len(obj["records"]),digest=sha(pack(obj)))
    return obj["next"]


def collect(pin):
    need(not TRACE.exists() and not FOLDER.exists() and not REPORT.exists())
    need(PRIVATE.resolve()==PRIVATE and FOLDER.resolve()==FOLDER)
    FOLDER.mkdir(parents=True)
    s=c.Session(TRACE)
    try:
        s.note("plan",digest=pin)
        for year,index,n in pages():
            if index==0:
                cursor="*"
                seen=set()
            need(cursor not in seen)
            seen.add(cursor)
            cursor=project(s,year,n,index,cursor)
            print("stored",year,index,flush=True)
        s.note("complete")
    except BaseException as exc:
        s.note("interrupted",error=type(exc).__name__)
        raise RuntimeError(type(exc).__name__) from None
    finally:
        s.close()


def events(raw,pin):
    logs=list(map(json.loads,raw.splitlines()))
    need(raw==b"".join(map(pack,logs)) and len(logs)>1)
    need([z["index"] for z in logs]==list(range(len(logs))))
    times=[datetime.fromisoformat(z["utc"]) for z in logs]
    need(times==sorted(times) and all(t.tzinfo is not None for t in times))
    starts=[t for z,t in zip(logs,times,strict=True) if z["event"]=="start"]
    need(all((b-a).total_seconds()>=1 for a,b in zip(starts,starts[1:])))
    need(logs[0]["event"]=="plan" and logs[0]["digest"]==pin and logs[-1]["event"]=="complete")
    return iter(logs[1:-1])


def receive(logs,key,limit=16*1024**2):
    for i in range(3):
        a,b=next(logs),next(logs)
        need(a["event"]=="start" and a["slot"]==b["slot"]==key)
        need(a["attempt"]==b["attempt"]==i+1)
        if b["event"]=="received":
            need(re.fullmatch("[a-f0-9]{64}",b["sha256"]) and 0<b["bytes"]<=limit)
            return b
        need(b["event"]=="failed" and b["http"] in (*c.RETRY,None) and i<2)
    raise AssertionError("unreachable")


def load(pin):
    need(sha(read(LOCK))==pin and read(LOCK)==pack(method()))
    logs=events(read(TRACE),pin)
    expected=set()
    rows=[]
    for year,index,n in pages():
        if index==0:
            cursor="*"
            seen=set()
        need(cursor not in seen)
        seen.add(cursor)
        key=slot(year,index)
        received=receive(logs,key)
        z=next(logs)
        payload=read(path(year,index))
        obj=json.loads(payload)
        need(z["event"]=="projection" and z["slot"]==key and z["digest"]==sha(payload))
        need(obj["series"]==year and obj["page"]==index and obj["response"]==received["sha256"])
        need(obj["request"]==sha((c.API+c.search(year,cursor)).encode()))
        need(len(obj["records"])==z["records"]==min(WIDTH,n-index*WIDTH))
        need(obj==dict(series=year,page=index,response=obj["response"],request=obj["request"],
                       records=obj["records"],next=obj["next"]) and pack(obj)==payload)
        cursor=obj["next"]
        need((cursor is None)==(n<=(index+1)*WIDTH))
        for r in obj["records"]:
            need(set(r)=={*FIELDS,"date","serials","review","venue"})
            need(not r["date"] or date.fromisoformat(r["date"]).year==year)
            rows.append(dict(r,year=year))
        expected.add(path(year,index))
    need(next(logs,None) is None and len(rows)==sum(counts().values()))
    need(expected==set(FOLDER.iterdir()))
    return rows


def summarize(rows,past):
    """One disposition per row. Marginal aliases need not sum to dispositions."""
    groups=screen.components(past+rows)[len(past):]
    old_keys={k:{r[k] for r in past if r[k]} for k in FIELDS}
    repeated={k:Counter(r[k] for r in rows if r[k]) for k in FIELDS}
    pool=[]
    years={}
    for row,cluster in zip(rows,groups,strict=True):
        yr=str(row["year"])
        v=years.setdefault(yr,dict(positions=0,any_prior=0,prior_aliases=Counter(),
                                    repeated=Counter(),flow=Counter(dict.fromkeys(STATES,0))))
        v["positions"]+=1
        hits=[k for k in FIELDS if row[k] and row[k] in old_keys[k]]
        duplicates=[k for k in FIELDS if row[k] and repeated[k][row[k]]>1]
        v["any_prior"]+=int(bool(hits))
        v["prior_aliases"].update(hits)
        v["repeated"].update(duplicates)
        if not screen.valid(row) or not row["review"]:
            status="incomplete"
        elif duplicates:
            status="duplicate"
        elif hits:
            status="earlier"
        else:
            need(cluster)
            status="retained"
            pool.append(dict(row,cluster=cluster))
        v["flow"][status]+=1
    pool.sort(key=lambda r:(r["year"],r["cluster"],r["date"],r["i"]))
    for yr,z in years.items():
        kept=[r for r in pool if str(r["year"])==yr]
        need(len(kept)==z["flow"]["retained"] and sum(z["flow"].values())==z["positions"])
        z["components"]=len({r["cluster"] for r in kept})
    return pool,dict(by_year=years,positions=len(rows),candidate=len(pool),
                     components=len({r["cluster"] for r in pool}),candidates_digest=sha(pack(pool)),
                     identities_digest=sha(pack(rows)),history=len(past),prior_digest=sha(pack(past)))


def review(pin,build=False):
    data=load(pin)
    pool,obj=summarize(data,historical())
    obj.update(plan=pin,ledger=sha(read(TRACE)))
    if build:
        new(REPORT,obj)
    need(read(REPORT)==pack(obj))
    for yr,z in obj["by_year"].items():
        print(yr,"positions",z["positions"],"any prior",z["any_prior"],dict(z["flow"]),
              "components",z["components"])
    print("report",sha(pack(obj)))
    return pool


def main(args):
    if args==["--plan"]:
        need(not any(p.exists() for p in (TRACE,FOLDER,REPORT)))
        new(LOCK,method())
        print("frame lock",sha(read(LOCK)))
        return
    need(len(args)==2 and args[0] in ("--collect","--verify"))
    need(read(LOCK)==pack(method()) and sha(read(LOCK))==args[1])
    if args[0]=="--collect":
        collect(args[1])
    review(args[1],args[0]=="--collect")


if __name__=="__main__":
    main(sys.argv[1:])
