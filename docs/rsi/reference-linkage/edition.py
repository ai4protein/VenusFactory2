"""Separate, edition-specific access feasibility. No article or journal substitution."""
from collections import Counter
import json
import sys

import catalogue as c
import reading
import frame
import object_source as source
import reserve as pilot
import trial_format as trial
from catalogue import HERE, PRIVATE, need, new, read, sha, pack

FIRST="9415365ebd2db87cc36ba0132848717b1b996a476fd0fa6ee98dd97b88bd16e2"
SALT="versioned-open-article-2026-1"
N=8
LOCK=HERE/"edition.lock"
REPORT=HERE/"edition.json"
TRACE=HERE/"edition.jsonl"
LIST=PRIVATE/"edition.json"
FOLDER=PRIVATE/"edition"
FILES=("EDITION.md","edition.py","test_edition.py","object_source.py","reading.py","trial_format.py",
       "reserve.py","reservation.lock","format.json","format.jsonl","catalogue.py")


def inputs():
    need(sha(read(pilot.LOCK))==FIRST)
    need(sha(read(pilot.REPORT))=="1c67da12f87fb4cd7037f33973e845cb08e655840237cb91abbd48fbc848ccb1")
    need(json.loads(read(pilot.REPORT))["total"]["states"]=={"unavailable":24})
    logs=list(map(json.loads,read(pilot.TRACE).splitlines()))
    need([x["http"] for x in logs if x["event"]=="failed"]==[500]*72)
    return dict(salt=SALT,source=source.OFFICIAL,files=c.hashes(FILES),earlier=FIRST,per_group=N,
                base=pilot.inputs())


def select(pool,previous,n=N):
    counts=Counter(v["cluster"] for v in pool)
    used={r["cluster"] for r in previous}
    first={k for r in previous for k in reading.record_tags(r)}
    keep=[r for r in pool if counts[r["cluster"]]==1 and r["cluster"] not in used
          and reading.record_tags(r).isdisjoint(first)]
    values=[]
    for label in pilot.GROUPS:
        rows=[r for r in keep if r["stratum"]==label]
        need(len(rows)>=n)
        rows.sort(key=lambda r:sha(pack([SALT,label,r["cluster"]])))
        values.extend(rows[:n])
    need(len(values)==len({v["cluster"] for v in values})==n*len(pilot.GROUPS))
    return values


def plan(build=False):
    if build:
        need(not any(p.exists() for p in (TRACE,REPORT,LIST,FOLDER,LOCK)))
    spec=inputs()
    pool,first=pilot.plan()
    trial.verify(FIRST)
    values=select(pool,first)
    spec.update(selection=sha(pack(values)),requests=sha(pack([source.address(v) for v in values])))
    if build:
        new(LIST,values)
        new(LOCK,spec)
    need(read(LOCK)==pack(spec) and read(LIST)==pack(values))
    print("edition",len(values),"plan",sha(read(LOCK)))
    return values


def frozen(pin):
    spec=inputs()
    need(sha(read(LOCK))==pin)
    data=read(LIST)
    values=json.loads(data)
    spec.update(selection=sha(data),requests=sha(pack([source.address(v) for v in values])))
    need(len(values)==N*len(pilot.GROUPS) and data==pack(values) and read(LOCK)==pack(spec))
    earlier=pilot.frozen(FIRST)
    for k in ("i","c","cluster","t","d","ascii"):
        need({v[k] for v in values}.isdisjoint(r[k] for r in earlier))
    return values


def path(i):
    return FOLDER/f"{i:03d}.json"


def collect(pin):
    records=frozen(pin)
    need(FOLDER.resolve()==FOLDER and not any(p.exists() for p in (TRACE,FOLDER,REPORT)))
    FOLDER.mkdir()
    s=c.Session(TRACE,source.read_xml)
    run=0
    try:
        s.note("plan",digest=pin)
        for i,row in enumerate(records):
            status,data=source.get(s,row,f"edition-{i}")
            obj=reading.structure(data,row) if data is not None else dict(state=status)
            projection=dict(position=i,stratum=row["stratum"],result=obj,response=sha(data) if data else None)
            new(path(i),projection)
            s.note("stored",position=i,group=row["stratum"],digest=sha(pack(projection)),state=obj["state"])
            run=run+1 if status=="unavailable" else 0
            print("stored",i,obj["state"],flush=True)
            need(run<3,"interruption")
        s.note("complete")
    except BaseException as exc:
        s.note("interrupted",error=type(exc).__name__)
        raise RuntimeError(type(exc).__name__) from None
    finally:
        s.close()


def recover(pin):
    records=frozen(pin)
    logs=frame.events(read(TRACE),pin)
    data=[]
    run=0
    for i,row in enumerate(records):
        state,digest=source.recover(logs,f"edition-{i}")
        run=run+1 if state=="unavailable" else 0
        need(run<3)
        event=next(logs)
        raw=read(path(i))
        entry=json.loads(raw)
        need(event["event"]=="stored" and event["digest"]==sha(raw) and raw==pack(entry))
        need(event["position"]==entry["position"]==i)
        need(event["group"]==entry["stratum"]==row["stratum"] and entry["response"]==digest)
        result=entry["result"]
        reason=result["state"]
        need(reason==event["state"])
        if state=="received":
            need(reason in reading.REASONS or reason=="parsed")
        else:
            need(reason==state)
        if reason=="parsed":
            need(12<=result["titles"]<=200 and 0<=result["contexts"]<=result["titles"])
            need(result["meta"]["license"]==reading.PUBLIC)
            need(result["reference_keys"]==sorted(set(result["reference_keys"])))
        else:
            need(result==dict(state=reason))
        data.append(entry)
    need(next(logs,None) is None and set(FOLDER.iterdir())=={path(i) for i in range(len(records))})
    return data


def verify(pin,build=False):
    sys.addaudithook(frame.offline)
    data=recover(pin)
    groups={p:trial.summarize([v for v in data if v["stratum"]==p]) for p in pilot.GROUPS}
    report=dict(plan=pin,ledger=sha(read(TRACE)),projections=sha(pack(data)),
                groups=groups,total=trial.summarize(data))
    if build:
        new(REPORT,report)
    need(pack(report)==read(REPORT))
    for group,v in groups.items():
        print(group,dict(v["states"]),v["contexts"])
    print("edition report",sha(read(REPORT)))
    return data


if __name__=="__main__":
    if sys.argv[1:]==["--plan"]:
        plan(True)
    elif len(sys.argv)==3 and sys.argv[1]=="--verify-plan":
        need(frozen(sys.argv[2])==plan())
    else:
        need(len(sys.argv)==3 and sys.argv[1] in ("--collect","--verify"))
        if sys.argv[1]=="--collect":
            collect(sys.argv[2])
        verify(sys.argv[2],sys.argv[1]=="--collect")
