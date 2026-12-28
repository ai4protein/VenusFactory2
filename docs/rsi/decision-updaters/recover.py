"""Bisect a leaf whose source returned repeated transient errors."""
import sys
import traceback

import intake as base
import multiple as original
from intake import HERE, audit, digest, hashed, need, save
import json

CHILDREN = HERE/"subranges.jsonl"


def log(event):
    audit(event,ledger=CHILDREN)


def trigger(rows,page,request):
    need(len(rows)>=5 and rows[-1]["stage"]=="stopped" and rows[-1]["state"]=="failed")
    for i,item in enumerate(rows[-5:-1],1):
        need(item["stage"]=="request" and item["state"]=="failed" and item["attempt"]==i)
        need(item["page"]==page and item["request"]==request)
        need(item.get("http") in base.TEMPORARY or "http" not in item)


def receipt(info,sublog):
    chunks = base.paired(sublog)
    need(info["state"]=="ok" and info["stage"]=="assembled")
    page = info["page"]
    need(len(chunks)>=2*info["ordinal"] and info["ordinal"]>=1)
    children = chunks[2*info["ordinal"]-2:2*info["ordinal"]]
    need(page>=1 and [c["page"] for c in children]==[2*info["ordinal"]-1,2*info["ordinal"]])
    span,entry = original.leaves()[page-1]
    need(entry["request"]==info["request"] and entry["page"]==info["previous"])
    need(info["total"]==sum(c["total"] for c in children)==entry["total"])
    for child,key,pin in zip(children,base.split(span),info["parts"],strict=True):
        need(child["parent"]==page and child["request"]==hashed(base.url(key)) and child["digest"]==pin)


def reconstruct(record,folder):
    """Local check of retained projections before real scores are opened."""
    rows = []
    for i,pin in enumerate(record["parts"],1):
        raw = (folder/f"sub-{record['page']}-{i}.json").read_bytes()
        need(digest(raw)==pin)
        block = json.loads(raw)
        need(len(block["rows"])==block["total"])
        rows.extend(block["rows"])
    need(len(rows)==record["total"])
    need(digest(base.pack(dict(total=len(rows),rows=rows)))==record["digest"])


def recover(page):
    rows = list(map(json.loads,original.NEW.read_bytes().splitlines()))
    previous = original.receipts(rows)
    need(page==len(previous)+1 and rows[-1]["stage"]=="stopped")
    span,prior = original.leaves()[page-1]
    trigger(rows,page,prior["request"])
    old = (base.cache()/f"slice-{prior['page']}.json").read_bytes()
    need(digest(old)==prior["digest"])
    ordinal = 1+sum(v["stage"]=="assembled" for v in rows)
    records = list(map(json.loads,CHILDREN.read_bytes().splitlines())) if CHILDREN.exists() else []
    pages = base.paired(records)
    need(2*ordinal-2<=len(pages)<2*ordinal+1)
    combined,parts = [],[]
    opener = base.build_opener(base.Direct())
    for i,key in enumerate(base.split(span),1):
        n = 2*ordinal-2+i
        meta = dict(stage="slice",page=n,request=hashed(base.url(key)),parent=page)
        path = original.cache()/f"sub-{page}-{i}.json"
        if n<=len(pages):
            msg = pages[n-1]
            need(all(msg[k]==v for k,v in meta.items()))
            raw = path.read_bytes()
            need(digest(raw)==msg["digest"])
            section = json.loads(raw)
            need(section["total"]==msg["total"])
        else:
            need(not path.exists())
            section = base.fetch(opener,key,n,log=log,parser=original.parse)
            msg = dict(meta,state="ok",total=section["total"],digest=save(path,section))
            log(msg)
        parts.append(msg["digest"])
        combined.extend(section["rows"])
    block = dict(total=len(combined),rows=combined)
    original.verify(json.loads(old),block)
    record = dict(stage="assembled",state="ok",page=page,previous=prior["page"],
                  request=prior["request"],total=len(combined),ordinal=ordinal,parts=parts)
    receipt(record,list(map(json.loads,CHILDREN.read_bytes().splitlines())))
    record["digest"] = save(original.cache()/f"leaf-{page}.json",block)
    original.write(record)
    print(record)


if __name__=="__main__":
    try:
        need(len(sys.argv)==2)
        recover(int(sys.argv[1]))
    except Exception as exc:
        info = dict(stage="stopped",state="failed",kind=type(exc).__name__,
                    lines=[fr.lineno for fr in traceback.extract_tb(exc.__traceback__) if fr.filename==__file__])
        log(info)
        print(info)
        raise SystemExit(1)
