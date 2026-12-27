"""Reconstruct exclusions and release only nonidentifying cluster and window summaries."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import platform
import re
import sys
import traceback
import unicodedata
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
LIB = HERE.parent
if not (LIB/"pilot.py").exists():
    LIB = HERE.parent/"section-replay"/"docs"/"rsi"/"section-review"
PROTOCOL = "de445a14c4d2343047a5059e116fe4262e58c24b893c6c3856e31f62a6faf651"
COVERAGE = "20744caa060c347461e362845bb36e59e2bbd1f01358f05b5a88a6973445b32f"
WINDOWS = "54010941767b8d18dcd2528875225f84378182bfface622b9a0960f6ba7cd338"
PINS = {
    "pilot.py":"72d6205eb94097cc8922623836abe152cc2704f6db38305612038e7c7747b00f",
    "catalogue.py":"9d429c374222c3ab6b12a399be1fc2a7cc9d5ec1e42f7989330dd023dc34ed3e",
    "inventory.py":"816d0b67123dcaf65e7410050a7c7dc3be615989e6e7c1390ece25982628acdc",
    "coverage-20744caa060c.json":COVERAGE,
    "panels-54010941767b.json":WINDOWS,
    "revision/selector.py":"77940eb24a8f1bc42e096a20d9b0ddd819ee62292bae4f38e79ec1258098c32f",
    "revision/scoring.py":"c83d249d7b8102c06d25648a48951164f0ef2401841adadae6aed597b6b1aa9e",
    "revision/coefficients.json":"0aed4338bd630a52ec281e5d4abef264c8a157eb720ea12bdd433c921e0816cd",
}
for path,expected in PINS.items():
    if sha256((LIB/path).read_bytes()).hexdigest()!=expected:
        raise ValueError("Source mismatch "+path)
sys.path[:0] = [str(LIB),str(LIB/"revision")]
import pilot
import catalogue as c
from catalogue import need,sha,wire,text

HISTORY = (3,4,5,6)
FUTURE = (7,8,9,10,11)


def clean(value):
    return "".join(ch for ch in unicodedata.normalize("NFKD",value.casefold()) if ch.isalpha())


@dataclass(frozen=True)
class Names:
    robust:frozenset
    weak:frozenset
    incomplete:bool


def authors(p):
    items=p.findall("MedlineCitation/Article/AuthorList/Author")
    strong=set()
    weak=set()
    incomplete=not items
    for item in items:
        keys=set()
        for node in item.findall("Identifier"):
            if node.get("Source","").casefold()=="orcid":
                val=text(node).upper().removeprefix("HTTPS://ORCID.ORG/").removeprefix("HTTP://ORCID.ORG/")
                val=val.replace("-","")
                if re.fullmatch("[0-9]{15}[0-9X]",val):
                    keys.add(("orcid",val))
        family=clean(text(item.find("LastName")))
        given=text(item.find("ForeName"))
        group=clean(text(item.find("CollectiveName")))
        initials=clean(text(item.find("Initials"))) or "".join(clean(w)[:1] for w in given.split())
        if family and any(len(clean(v))>=2 for v in given.split()):
            keys.add(("name",family,clean(given)))
        if group:
            keys.add(("collective",group))
        if family and initials:
            weak.add((family,initials))
        if not keys:
            incomplete=True
        strong.update(keys)
    return Names(frozenset(strong),frozenset(weak),incomplete)


def parse(raw,ids,month):
    rows=pilot.parse(raw,ids,month)
    names={}
    for (_,reason,item),p in zip(rows,ET.fromstring(raw),strict=True):
        if reason=="kept":
            names[item.rank]=authors(p)
    return rows,names


def harvest(months):
    need(months in (HISTORY,FUTURE))
    c.MONTHS=months
    roster={m:c.find(m) for m in months}
    need(sum(map(len,roster.values()))==len(set().union(*roster.values())))
    meta=dict(membership=sha(wire(roster)),months=list(map(len,roster.values())))
    c.stamp("roster",period=months,**meta)
    print("roster",months,meta,flush=True)
    if months==HISTORY:
        old=json.loads((LIB/"coverage-20744caa060c.json").read_bytes())["counts"]
        need(all(meta[k]==old[k] for k in meta))
    rows=[]
    names={}
    for m,items in roster.items():
        for start in range(0,len(items),150):
            ids=items[start:start+150]
            group,a=c.get("efetch",dict(id=",".join(ids),retmode="xml"),lambda raw:parse(raw,ids,m))
            rows.extend(group)
            need(not names.keys() & a.keys())
            names.update(a)
            if start+150>=len(items) or start%1500==0:
                print("validated",m,start+len(ids),flush=True)
    need(roster=={m:c.find(m) for m in months})
    return rows,names,meta


def reference():
    rows,names,meta=harvest(HISTORY)
    data,flow=pilot.cohort(rows)
    flow.update(meta)
    old=json.loads((LIB/"coverage-20744caa060c.json").read_bytes())["counts"]
    need(flow==old)
    result=dict(coverage=COVERAGE,models=pilot.MODELS,values=pilot.measure(data))
    need(sha(wire(result))==WINDOWS)
    journals={g[0].journal for g in data}
    ids={v.rank for g in data for v in g}
    need((len(journals),len(ids))==(115,920))
    marked={k for marks,r,v in rows if r=="kept" and v.rank in ids for k in marks}
    strong={key for i in ids for key in names[i].robust}
    weak={key for i in ids for key in names[i].weak}
    report=dict(journals=len(journals),papers=len(ids),partial=sum(names[i].incomplete for i in ids),
                no_key=sum(not names[i].robust for i in ids),coverage=COVERAGE,summary=WINDOWS)
    c.stamp("reference",**report)
    print("verified reference",report,flush=True)
    return (journals,marked,strong,weak),report


def date_of(v):
    return v.month,v.day


def select(entries):
    pending=sorted(entries,key=lambda v:(v.month,v.day,v.rank))
    if len(pending)<8:
        return [],"too_few"
    selected=[]
    for _ in range(3):
        if len(pending)<2:
            return [],"day_boundary"
        selected.extend(pending[:2])
        pending=[v for v in pending[2:] if date_of(v)>date_of(selected[-1])]
    if len(pending)<2:
        return [],"day_boundary"
    selected.extend(pending[-2:])
    need(all(date_of(selected[i])<date_of(selected[i+1]) for i in (1,3,5)))
    return selected,"chosen"


def clusters(groups):
    # The union of author keys over all selected reports in the journal.
    parent=list(range(len(groups)))
    def first(i):
        while parent[i]!=i:
            parent[i]=parent[parent[i]]
            i=parent[i]
        return i
    seen={}
    for i,g in enumerate(groups):
        for key in g:
            a,b=first(i),first(seen.setdefault(key,i))
            parent[max(a,b)]=min(a,b)
    roots={}
    return [roots.setdefault(first(i),len(roots)) for i in range(len(groups))]


def extract(ref,rows,names):
    journals,marked,strong,weak=ref
    hits=Counter(k for keys,_,_ in rows for k in set(keys))
    flow=Counter()
    stages=Counter()
    bank=defaultdict(list)
    for keys,r,v in rows:
        if any(hits[k]>1 for k in keys):
            r="duplicate"
        elif r=="kept":
            if v.journal in journals:
                r="prior_journal"
            elif any(k in marked for k in keys):
                r="prior_record"
            elif not names[v.rank].robust:
                r="no_author"
            elif names[v.rank].robust & strong:
                r="prior_author"
            else:
                bank[v.journal].append(v)
        flow[r]+=1
    chosen=[]
    strict=[]
    half=[]
    keys=[]
    for _,group in sorted(bank.items()):
        g,why=select(group)
        stages[why]+=1
        if not g:
            continue
        chosen.append(g)
        strict.append(all(not names[v.rank].incomplete and not names[v.rank].weak & weak for v in g))
        half.append(date_of(g[3])<=(9,15)<date_of(g[4]))
        keys.append({k for v in g for k in names[v.rank].robust})
    labels=clusters(keys)
    sizes=Counter(labels)
    n=len(chosen)
    need(sum(flow.values())==len(rows) and flow["kept"]==sum(map(len,bank.values())))
    need(n==stages["chosen"]==len(labels))
    flags=[dict(component=k,strict=u,balanced=w) for k,u,w in zip(labels,strict,half,strict=True)]
    meta=dict(records=dict(flow),journals=dict(stages),n=n,partial=sum(names[v.rank].incomplete for g in chosen for v in g),
              components=len(sizes),largest=max(sizes.values(),default=0),
              stricter=sum(strict),balanced=sum(half),single=sum(v==1 for v in sizes.values()),
              assignment=sha(wire([[v.rank for v in g] for g in chosen])),
              input=sha(wire([[v.projection for v in g] for g in chosen])),flags=sha(wire(flags)))
    return chosen,flags,meta


def commit(prefix,payload):
    raw=wire(payload)
    pin=sha(raw)
    path=HERE/(prefix+"-"+pin[:12]+".json")
    if path.exists():
        need(path.read_bytes()==raw)
    else:
        with path.open("xb") as f:
            f.write(raw)
    c.stamp(prefix,digest=pin)
    print(prefix,pin,flush=True)
    return pin


def main():
    c.LOG=HERE/"acquisition.jsonl"
    code=sha(Path(__file__).read_bytes())
    need(sha((HERE/"PROTOCOL.md").read_bytes())==PROTOCOL)
    c.stamp("start",plan=PROTOCOL,engine=code,python=platform.python_version())
    try:
        ref,description=reference()
        rows,names,search=harvest(FUTURE)
        groups,flags,flow=extract(ref,rows,names)
        print("flow",flow,flush=True)
        pin=commit("sampling",dict(protocol=PROTOCOL,engine=code,reference=description,search=search,flow=flow))
        if groups:
            values=[[pilot.score([v.projection for v in g[i:i+2]]) for i in range(0,8,2)] for g in groups]
            commit("external",dict(sampling=pin,models=pilot.MODELS,groups=flags,values=values))
        c.stamp("finish",n=len(groups))
    except BaseException as exc:
        frames=[v.lineno for v in traceback.extract_tb(exc.__traceback__)]
        c.stamp("abort",kind=type(exc).__name__,lines=frames)
        print(type(exc).__name__,frames,flush=True)
        raise SystemExit(1) from None


if __name__=="__main__":
    main()
