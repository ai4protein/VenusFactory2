"""Strictly partition the same search into single-page leaves after a short page."""
from collections import Counter
from datetime import date,timedelta
import json
import sys
import traceback

import collect as io
from collect import (DATES, SIZE, HERE, need, hashed, digest, pack, assign,
                     save, build_opener, Direct, cache)

LEDGER = HERE/"ranges.jsonl"


def spans(m):
    for lo in range(1,DATES[m]+1,4):
        yield (date(2026,m,lo),date(2026,m,min(lo+3,DATES[m])),
               date(2026,1,1),date(2026,11,30))


def split(span):
    a,b,c,d = span
    if a<b:
        mid = a+(b-a)//2
        return (a,mid,c,d),(mid+timedelta(1),b,c,d)
    need(c<d)
    mid = c+(d-c)//2
    return (a,b,c,mid),(a,b,mid+timedelta(1),d)


def expression(span):
    a,b,c,d = span
    return io.QUERY+f" AND FIRST_PDATE:[{a} TO {b}] AND FIRST_IDATE:[{c} TO {d}]"


def url(key):
    return io.BASE+io.urlencode(dict(query=key,pageSize=SIZE,cursorMark="*",
                                     resultType="lite",format="json"))


def write(item):
    io.audit(item,ledger=LEDGER)


def paired(log):
    chunks = []
    pending = None
    for row in log:
        if row["stage"]=="request":
            need(pending is None)
            if row["state"]=="ok":
                need(row["http"]==200)
                pending = row
            else:
                need(row["state"]=="failed")
        elif row["stage"]=="slice":
            need(pending and row["state"]=="ok")
            need(all(row[k]==pending[k] for k in ("month","page","request","records")))
            need(pending["found"]==row["total"])
            chunks.append(row)
            pending = None
        else:
            need(row["stage"] in ("stopped","complete") and pending is None)
    need(pending is None)
    return chunks


def retrieve(folder,live=False,ledger=LEDGER):
    log = [json.loads(l) for l in ledger.read_bytes().splitlines()] if ledger.exists() else []
    chunks = paired(log)
    done = [v for v in log if v["stage"]=="complete"]
    need(len(done)==int(not live))
    if live:
        need(ledger==LEDGER)
        folder.mkdir(exist_ok=True)
        opener = build_opener(Direct())
    data = []
    number = 0
    totals = {}

    def visit(span):
        nonlocal number
        month = span[0].month
        key = expression(span)
        number += 1
        path = folder/f"slice-{number}.json"
        meta = dict(stage="slice",month=month,page=number,request=hashed(url(key)))
        if number<=len(chunks):
            receipt = chunks[number-1]
            need(all(receipt[k]==v for k,v in meta.items()))
            raw = path.read_bytes()
            need(digest(raw)==receipt["digest"])
            block = json.loads(raw)
            need(receipt["records"]==min(block["total"],SIZE) and receipt["total"]==block["total"])
        else:
            need(live and not path.exists())
            block = io.request(opener,month,number,"*",0,None,write=write,expression=key)
            if block["total"]>SIZE:
                # Split nodes carry counts alone. No partial node contributes any row.
                block = dict(rows=[],total=block["total"])
            write(dict(meta,state="ok",digest=save(path,block),records=min(SIZE,block["total"]),
                       total=block["total"]))
        total = block["total"]
        if total>SIZE:
            need(not block["rows"])
            need(sum(visit(s) for s in split(span))==total)
        else:
            need(len(block["rows"])==total and block["next"] is None)
            for row,_ in block["rows"]:
                for field,l,h in (("p",0,1),("x",2,3)):
                    value = row[field]
                    need(not value or str(span[l])<=value<=str(span[h]))
            data.extend(block["rows"])
        return total

    for m in DATES:
        totals[m] = sum(visit(s) for s in spans(m))
    need(number>=len(chunks))
    rows = [r for r,_ in data]
    fit,dev = assign(rows)
    report = dict(stage="complete",state="ok",records=len(rows),slices=number,monthly=totals,
                  missing_doi=sum(not r["d"] for r in rows),
                  repeated={k:sum(n for v,n in Counter(r[k] for r in rows).items()
                                  if v and n>1) for k in "itd"},
                  training=len(fit),groups=len(dev),later=sum(map(len,dev.values())),
                  capacities=dict(sorted(Counter(len(group)//24 for group in dev.values()).items())),
                  roster=digest(pack([fit,dev])))
    if live:
        write(report)
        print(pack(report).decode())
    else:
        need(number==len(chunks) and all(done[0][k]==v for k,v in json.loads(pack(report)).items()))
    return data,fit,dev


if __name__=="__main__":
    if sys.argv[1:]!=["--collect"]:
        raise SystemExit("Use --collect to start or resume the single-page search")
    try:
        retrieve(cache(),live=True)
    except Exception as exc:
        info = dict(stage="stopped",state="failed",kind=type(exc).__name__,
                    lines=[fr.lineno for fr in traceback.extract_tb(exc.__traceback__) if fr.filename==__file__])
        write(info)
        print(info)
        raise SystemExit(1)
