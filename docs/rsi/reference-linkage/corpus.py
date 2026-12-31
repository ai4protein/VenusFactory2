"""One fixed-edition request per eligible review with protected integer projections."""
from collections import Counter
import json
from pathlib import Path
import sys
import zlib

import catalogue as c
import coding
import edition
import frame
import identity_scan as scan
import object_source as src
import reading
from catalogue import HERE, PRIVATE, need, new, pack, read, sha

SWEEP="1417fc16237175709bb679fed2d94d59b0d8fc47d9bc9e14e1386dc1d8127d9d"
SALT="versioned-review-series-2026-1"
LOCK=HERE/"corpus.lock"
REPORT=HERE/"corpus.json"
TRACE=HERE/"corpus.jsonl"
IDENTITIES=PRIVATE/"links"
WORDS=PRIVATE/"tokens"
LIMIT=8*1024**2
FILES=("CORPUS.md","corpus.py","test_corpus.py","object_source.py","reading.py","coding.py",
       "test_coding.py","test_local_covariates.py","local_covariates.py","identity_scan.py",
       "identity_scan.json","identity_scan.lock","edition.json","catalogue.py")


def ordered(rows):
    for k in ("i","c","d","t","ascii"):
        need(all(r[k] for r in rows) and len({r[k] for r in rows})==len(rows))
    return sorted(rows,key=lambda r:sha(pack([SALT,r["i"]])))


def setup():
    rows=ordered(scan.checked(SWEEP))
    excluded=edition.frozen(scan.EDITION)+edition.pilot.frozen(edition.FIRST)
    for k in ("i","c","d","t","ascii","cluster"):
        need({v[k] for v in rows}.isdisjoint(r[k] for r in excluded))
    need(0<len(rows)<=445)
    files=c.hashes(FILES)
    files["parser"]=sha(read(frame.OLD/"markup.py"))
    files["vocabulary"]=sha(read(frame.OLD/"similarity.py"))
    obj=dict(sweep=SWEEP,series=sha(pack(rows)),requests=sha(pack([src.address(v) for v in rows])),
             salt=SALT,source=src.OFFICIAL,files=files,article_limit=src.LIMIT,size=len(rows),
             components=len({r["cluster"] for r in rows}),strata=Counter(r["stratum"] for r in rows))
    return rows,obj


def confirm(pin):
    rows,doc=setup()
    need(sha(read(LOCK))==pin and read(LOCK)==pack(doc))
    return rows


def paths(i):
    need(type(i) is int and 0<=i<445)
    return IDENTITIES/f"{i:04}.json",WORDS/f"{i:04}.z"


def unpack(data,n,pin):
    need(type(n) is int and 0<n<LIMIT)
    decoder=zlib.decompressobj()
    value=decoder.decompress(data,n+1)
    need(len(value)==n and decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail)
    need(sha(value)==pin)
    obj=json.loads(value)
    need(pack(obj)==value)
    return obj


def store(s,i,row):
    meta,words=paths(i)
    need(meta.resolve()==meta and words.resolve()==words and not meta.exists() and not words.exists())
    status,data=src.get(s,row,f"reading-{i}")
    if status=="received":
        record,tokens=coding.summary(data,row)
    else:
        record,tokens=dict(state=status),None
    evidence=dict(slot=i,stratum=row["stratum"],response=sha(data) if data else None,item=record,
                  sequences=None,bytes=0,compressed=None)
    if tokens is not None:
        raw=pack(tokens)
        encoded=zlib.compress(raw,level=5)
        with words.open("xb") as f:
            need(f.write(encoded)==len(encoded))
        evidence.update(sequences=sha(raw),bytes=len(raw),compressed=sha(encoded))
    new(meta,evidence)
    s.note("stored",position=i,group=row["stratum"],digest=sha(pack(evidence)),state=record["state"])
    return status,record["state"]


def new_series():
    need(not any(f.exists() for f in (TRACE,REPORT,IDENTITIES,WORDS)))
    need(IDENTITIES.resolve()==IDENTITIES and WORDS.resolve()==WORDS)


def collect(pin):
    rows=confirm(pin)
    new_series()
    IDENTITIES.mkdir()
    WORDS.mkdir()
    s=c.Session(TRACE,src.read_xml)
    progress=Counter()
    run=0
    try:
        s.note("plan",digest=pin)
        for i,row in enumerate(rows):
            status,reason=store(s,i,row)
            progress[reason]+=1
            run=run+1 if status=="unavailable" else 0
            if (i+1)%25==0 or i==len(rows)-1:
                print("completed",i+1,"parsed",progress["parsed"],"failures",i+1-progress["parsed"],flush=True)
            need(run<3,"stop after repeated transient failure")
        s.note("complete")
    except BaseException as exc:
        s.note("interrupted",error=type(exc).__name__)
        raise RuntimeError(type(exc).__name__) from None
    finally:
        s.close()


def validate(item,row,status,digest):
    need(item["stratum"]==row["stratum"] and item["response"]==digest)
    identity=item["item"]
    coding.validate_meta(identity)
    state=identity["state"]
    if status!="received":
        need(state==status and digest is None)
    else:
        need(state=="parsed" or state in reading.REASONS)
    if state=="parsed":
        need(reading.record_tags(row).issubset(identity["source"]["keys"]))
        need(not set(row["serials"]).isdisjoint(identity["source"]["serials"]))
        need(item["sequences"] and item["compressed"] and 0<item["bytes"]<LIMIT)
    else:
        need(item["sequences"] is None and item["compressed"] is None and item["bytes"]==0)


def sequences(item):
    need(item["item"]["state"]=="parsed")
    compressed=read(paths(item["slot"])[1])
    need(sha(compressed)==item["compressed"])
    tokens=unpack(compressed,item["bytes"],item["sequences"])
    coding.validate(item["item"],tokens)
    return tokens


def recover(pin,full=False):
    rows=confirm(pin)
    events=frame.events(read(TRACE),pin)
    data=[]
    ledgers=set()
    blocks=set()
    run=0
    for i,row in enumerate(rows):
        status,digest=src.recover(events,f"reading-{i}")
        run=run+1 if status=="unavailable" else 0
        need(run<3)
        z=next(events)
        meta,word=paths(i)
        raw=read(meta)
        obj=json.loads(raw)
        need(raw==pack(obj) and z["event"]=="stored" and sha(raw)==z["digest"])
        need(z["position"]==obj["slot"]==i and z["group"]==row["stratum"])
        validate(obj,row,status,digest)
        need(obj["item"]["state"]==z["state"])
        if z["state"]=="parsed":
            blocks.add(word)
            if full:
                sequences(obj)
        ledgers.add(meta)
        data.append(obj)
    need(next(events,None) is None and set(IDENTITIES.iterdir())==ledgers)
    if full:
        need(set(WORDS.iterdir())==blocks)
    return rows,data


def counts(items):
    reasons=Counter(row["item"]["state"] for row in items)
    good=[v["item"] for v in items if v["item"]["state"]=="parsed"]
    return dict(positions=len(items),states=reasons,bibliography=sum(len(v["refs"]) for v in good),
                links=sum(len(v["links"]) for v in good),
                contexts={str(k):sum(len(v["links"])>=k for v in good) for k in edition.trial.COUNTS})


def verify(pin,build=False,full=True):
    sys.addaudithook(frame.offline)
    rows,data=recover(pin,full)
    groups={k:counts([v for v in data if v["stratum"]==k]) for k in edition.pilot.GROUPS}
    attempts=list(map(json.loads,read(TRACE).splitlines()))
    sizes=Counter(z["event"] for z in attempts)
    doc=dict(plan=pin,ledger=sha(read(TRACE)),projection=sha(pack(data)),groups=groups,
             total=counts(data),events=sizes,returned=sizes["received"],
             errors=Counter(str(z["http"]) for z in attempts if z["event"]=="failed"))
    if build:
        need(full)
        new(REPORT,doc)
    need(read(REPORT)==pack(doc))
    print("articles",doc["total"],"events",dict(sizes),"report",sha(read(REPORT)))
    return rows,data


def main(args):
    if args==["--plan"]:
        new_series()
        rows,doc=setup()
        new(LOCK,doc)
        print("articles",len(rows),"components",doc["components"],"plan",sha(read(LOCK)))
        return
    need(len(args)==2 and args[0] in ("--collect","--verify","--check"))
    if args[0]=="--check":
        print("collection schedule",len(confirm(args[1])))
        return
    if args[0]=="--collect":
        collect(args[1])
    verify(args[1],args[0]=="--collect")


if __name__=="__main__":
    main(sys.argv[1:])
