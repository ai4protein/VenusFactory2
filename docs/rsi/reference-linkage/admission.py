"""Identity-only admission for the two review strata. No scores or article XML."""
from collections import Counter
from datetime import date
import json
import sys

import abstracts
import catalogue as c
import frame
import scope
from catalogue import HERE, PRIVATE, need, pack, new, read, sha

screen = frame.screen
PRIOR = frame.OLD
SCOPE = "09f2095df68287889700698625425249169e84a2cd6d0139688bbc86e70da61d"
PUBMED = "af10c04dc472ea9dd81e773b797a342b8bc5a19b99541427804e365122b88fa3"
FRAME = "7e18759b60d6de0dfe4791d926e046534a6479ea4aa4abb64751d8c5e1ac20d5"
SOURCES = ("ADMISSION.md","admission.py","test_admission.py","scope.json","scope.lock",
           "scope.py","frame.py","catalogue.py","abstracts.py")
ORDER = ("incomplete","duplicate","initial","citation","structured","catalogues","candidate")
LOCK = HERE/"admission.lock"
TRACE = HERE/"admission.jsonl"
REPORT = HERE/"admission.json"
FOLDER = PRIVATE/"admission"


def method():
    need(sha(read(scope.REPORT))=="4ae2a050ac5c7671c9a58a97d4f93e90b96f9bf72058f3133312ecb586acdeec")
    need(sha(read(frame.LOCK))==FRAME and sha(read(abstracts.LOCK))==PUBMED)
    info=scope.verify(SCOPE)
    need(info["metadata"]==list(scope.PANEL[1:]))
    return dict(files=c.hashes(SOURCES),order=list(ORDER),frame=FRAME,pubmed=PUBMED,
                prior={k:sha(read(PRIOR/k)) for k in ("legacy.json","additional.json","screening.json")},
                sources={k:info["counts"][k] for k in info["metadata"]})


def parse(raw,panel,n):
    need(0<n<=frame.WIDTH and panel in scope.PANEL[1:])
    obj=json.loads(raw)
    req=obj["request"]
    need(not obj.get("errorMessage") and req["queryString"]==scope.query(panel))
    need(req["resultType"].lower()=="lite" and int(req["pageSize"])==frame.WIDTH)
    need(req.get("cursorMark","*")=="*")
    need(type(obj["hitCount"]) is int and obj["hitCount"]==n)
    items=obj["resultList"]["result"]
    need(len(items)==n)
    rows=[]
    for item in items:
        rec=frame.old.project(item,date(2026,1,1),date(2026,12,31))
        need(not rec["date"] or date.fromisoformat(rec["date"]).month in (1,8,9,10,11,12))
        rows.append(dict(rec,stratum=panel,issue=str(item.get("pubYear"))=="2026"))
    return dict(stratum=panel,records=rows,response=sha(raw),
                request=sha((c.API+scope.search(panel,"*")).encode()))


def path(panel):
    need(panel in scope.PANEL[1:])
    return FOLDER/(panel+".json")


def collect(pin,plan):
    need(not any(v.exists() for v in (TRACE,REPORT,FOLDER)) and FOLDER.resolve()==FOLDER)
    FOLDER.mkdir()
    s=c.Session(TRACE)
    try:
        s.note("plan",digest=pin)
        for k,label in enumerate(scope.PANEL[1:]):
            n=plan["sources"][label]
            need(0<n<=frame.WIDTH)
            raw=s.obtain(scope.search(label,"*"),f"admission-{k}",limit=16*1024**2)
            payload=parse(raw,label,n)
            new(path(label),payload)
            s.note("identities",group=label,records=n,digest=sha(pack(payload)))
            print("collected",label,n,flush=True)
        s.note("complete")
    except BaseException as exc:
        s.note("interrupted",error=type(exc).__name__)
        raise RuntimeError(type(exc).__name__) from None
    finally:
        s.close()


def load(pin):
    plan=method()
    need(read(LOCK)==pack(plan) and sha(read(LOCK))==pin)
    logs=frame.events(read(TRACE),pin)
    rows=[]
    for k,panel in enumerate(scope.PANEL[1:]):
        event=frame.receive(logs,f"admission-{k}")
        step=next(logs)
        data=read(path(panel))
        obj=json.loads(data)
        need(data==pack(obj) and sha(data)==step["digest"])
        need(step["event"]=="identities" and step["group"]==obj["stratum"]==panel)
        need(obj["response"]==event["sha256"])
        need(obj["request"]==sha((c.API+scope.search(panel,"*")).encode()))
        need(len(obj["records"])==step["records"]==plan["sources"][panel])
        for r in obj["records"]:
            need(set(r)=={*frame.FIELDS,"date","serials","review","venue","stratum","issue"})
            need(r["stratum"]==panel and type(r["issue"]) is bool)
            rows.append(r)
    need(next(logs,None) is None)
    need(set(FOLDER.iterdir())=={path(p) for p in scope.PANEL[1:]})
    return rows


def earlier_catalogues(rows):
    index=screen.index(rows)
    raw=read(screen.BUNDLE/"probes.dat")
    need(sha(raw)==json.loads(read(screen.REPORT))["lookup"]["probes"]["sha256"])
    index["all_probes"]={raw[i:i+32].hex() for i in range(0,len(raw),32)}
    return index


def catalogue_hits(r,index):
    hits=screen.prior(r,index)
    if any(r[k] and r[k] in index["all_probes"] for k in ("t","d","ascii")):
        hits.append("probe_alias")
    return hits


def by_field(records):
    return {k:{r[k] for r in records if r[k]} for k in frame.FIELDS}


def disposition(rows,initial,past,structured,index):
    clusters=screen.components(past+initial+rows)[len(past)+len(initial):]
    earlier={"initial":by_field(initial),"citation":by_field(past)}
    repeated={k:Counter(r[k] for r in rows if r[k]) for k in frame.FIELDS}
    detail={p:dict(flow=Counter(dict.fromkeys(ORDER,0)),marginal=Counter(),aliases=Counter())
            for p in scope.PANEL[1:]}
    kept=[]
    for r,group in zip(rows,clusters,strict=True):
        z=detail[r["stratum"]]
        hits={label:[k for k in frame.FIELDS if r[k] and r[k] in keys[k]] for label,keys in earlier.items()}
        hits["duplicate"]=[k for k in frame.FIELDS if r[k] and repeated[k][r[k]]>1]
        hits["structured"]=["i"] if r["i"] in structured else []
        hits["catalogues"]=catalogue_hits(r,index)
        hits["incomplete"]=[k for k in ("review","issue","venue","serials","date",*frame.FIELDS) if not r[k]]
        if not hits["incomplete"] and not screen.valid(r):
            hits["incomplete"]=["invalid"]
        reason=next((k for k in ORDER[:-1] if hits[k]),"candidate")
        z["flow"][reason]+=1
        z["marginal"].update(k for k,v in hits.items() if v)
        z["aliases"].update(k+"/"+v for k,values in hits.items() for v in values)
        if reason=="candidate":
            need(group)
            kept.append(dict(r,cluster=group))
    kept.sort(key=lambda r:(r["cluster"],r["date"],r["i"]))
    for k,v in detail.items():
        series=[r for r in kept if r["stratum"]==k]
        need(v["flow"]["candidate"]==len(series))
        v["components"]=len({r["cluster"] for r in series})
    counts=Counter(r["cluster"] for r in kept)
    facts=dict(groups=detail,components=len(counts),candidate=len(kept),positions=len(rows),
               journals_by_minimum={str(n):sum(v>=n for v in counts.values()) for n in (1,2,3,4,6,8)},
               identities=sha(pack(rows)),retained=sha(pack(kept)))
    return kept,facts


def verify(pin,build=False):
    sys.addaudithook(frame.offline)
    data=load(pin)
    initial=frame.load(FRAME)
    need(sha(pack(initial))==json.loads(read(frame.REPORT))["identities_digest"])
    structured=abstracts.verify(PUBMED)
    history=frame.historical()
    selected,summary=disposition(data,initial,history,structured,earlier_catalogues(data))
    summary.update(plan=pin,ledger=sha(read(TRACE)))
    if build:
        new(REPORT,summary)
    need(read(REPORT)==pack(summary))
    for k,v in summary["groups"].items():
        print(k,dict(v["flow"]),v["components"])
    print("candidates",len(selected),"journals",summary["components"],"report",sha(read(REPORT)))
    return selected


def main(args):
    if args==["--plan"]:
        need(not any(f.exists() for f in (TRACE,FOLDER,REPORT)))
        new(LOCK,method())
        print("plan",sha(read(LOCK)))
        return
    need(len(args)==2 and args[0] in ("--collect","--verify"))
    plan=method()
    need(read(LOCK)==pack(plan) and sha(read(LOCK))==args[1])
    if args[0]=="--collect":
        collect(args[1],plan)
    verify(args[1],args[0]=="--collect")


if __name__=="__main__":
    main(sys.argv[1:])
