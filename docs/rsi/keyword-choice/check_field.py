"""Bind every observed translation, including the two All Fields properties."""
from datetime import date
from pathlib import Path
import json
import frame_counts as f
import frame_ids as g
from frame_counts import need,digest,wire

def literal(terms,years):
    words=" OR ".join('"'+v+'"[Title]' for v in terms)
    dates=" OR ".join(f"{y}/01/01:{y}/12/31[Date - Publication]" for y in years)
    if len(years)>1:dates="("+dates+")"
    return (f'(({words}) AND "english"[Language] AND "journal article"[Publication Type] AND '
            f'"hasabstract"[All Fields] AND "haskeyword"[All Fields] AND {dates}) '
            'NOT ("protein"[Title] OR "proteins"[Title])')

def verify():
    c=json.loads(f.OUT.read_bytes())
    d=json.loads((f.HERE/"inventory.json").read_bytes())
    need(d["source"]["counts"]==digest(f.OUT.read_bytes()) and c["ledger"]==digest(f.LOG.read_bytes()),"counts")
    need(d["source"]["ledger"]==digest(g.LOG.read_bytes()),"changed ledger")
    counts=[json.loads(x) for x in f.LOG.read_bytes().splitlines()]
    ids=[json.loads(x) for x in g.LOG.read_bytes().splitlines()]
    need(len(counts)==15 and len(ids)==12 and ids==d["source"]["events"],"request coverage")
    annual={r["request"]:r for r in ids}
    for r,(name,when,q,url) in zip(counts,f.requests(),strict=True):
        terms,=[pair for pair in f.TERMS if pair[0]==name]
        years=(when,) if when!="union" else f.YEARS
        need((r["topic"],r["year"],r["query"],r["url_digest"])==(name,when,q,digest(url.encode())),"request")
        need(r["translation"]==literal(terms,years) and r["status"]==200 and not any(r["flags"].values()),"field mismatch")
        need(r["total"]==c["topics"][name][str(when)],"total")
        if when!="union":
            k=digest(g.url(terms,when,date(when,1,1),date(when,12,31)).encode())
            data=(g.BASE/(k+".json")).read_bytes()
            meta=json.loads(data)
            g.validate(meta)
            event=annual.pop(k)
            need(event["status"]==200 and event["saved"]==digest(data),"projection")
            need(meta["translation"]==literal(terms,years) and meta["count"]==len(meta["ids"])==r["total"]<=9999,
                 "unverified translation or split")
    need(not annual and d["permitted"],"remaining queries")
    return d

if __name__=="__main__":
    x=verify()
    print("verified all 27 requests", x["candidates"],x["distinct"],x["duplicates"])
