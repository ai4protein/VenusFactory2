"""Single-page membership checks and exact lookups after the recorded boundary overlap."""
import argparse
from collections import Counter
from datetime import date, timedelta
from functools import partial
import json

import acquire as old
from reader import BASE, PRIVATE, address, digest, events, query, request, require, save, wire

ROOT = PRIVATE/"dated"
CAP = 1000
DAY = timedelta(days=1)


def prefix():
    locked = json.loads((BASE/"cursor_failure.json").read_bytes())
    log = events(old.DEST)
    require(log==locked["attempts"] and len(log)==100,"interrupted source")
    records = {}
    for year,pages,size in [(2019,22,4303),(2020,28,8167)]:
        cursor = "*"
        for i in range(pages):
            url = address(query("MED","TITLE_ABS",year),"core",old.PAGE,cursor)
            page = request(old.DEST, f"med-{year}-{i:04d}",url,None,False)
            require(page["size"]==size and len(page["rows"])==min(200,size-i*200),"prefix count")
            for j,row in enumerate(page["rows"]):
                key = row["number"]
                if (year,i,j)==(2020,27,0):
                    require(records.get(key)==row and previous==key,"boundary event")
                else:
                    require(key not in records,"other duplicate")
                require(row["year"]==year,"prefix year")
                records[key] = row
                previous=key
            cursor=page["cursor"]
    require(len(records)==9902 and digest(wire(records))==locked["union"],"prefix fingerprint")
    return records


def dates(y):
    boundaries = [date(1000,1,1),*[date(y,m,1) for m in range(1,13)],
                  date(y+1,1,1),date(3000,1,1)]
    return [(a,b-DAY) for a,b in zip(boundaries,boundaries[1:])]


def roster(data):
    size = data["hitCount"]
    require(type(size) is int and size>=0, "unexpected count")
    items = data["resultList"]["result"]
    require(len(items)==min(CAP,size),"single response coverage")
    ids = [r["id"] for r in items]
    require(all(x["source"]=="MED" and old.check_id(x["id"],"MED") for x in items)
            and len(set(ids))==len(ids), "identifier census")
    return dict(size=size, rows=sorted(ids),cursor="")


def annual(y,live):
    phrase = query("MED","TITLE_ABS",y)
    count = request(ROOT,f"count-{y}",address(phrase,"idlist",CAP),roster,live)
    require(count["size"]=={2019:4303,2020:8167}.get(y,count["size"]),"changed annual count")
    total = {}
    def visit(lo,hi):
        field = f"FIRST_PDATE:[{lo} TO {hi}]"
        label = f"bin-{y}-{lo}-{hi}"
        url = address(phrase+" AND "+field,"idlist",CAP)
        page = request(ROOT,label,url,roster,live)
        if page["size"]>CAP:
            require(hi>lo,"a day exceeds capacity")
            mid = lo+timedelta(days=(hi-lo).days//2)
            a,b = visit(lo,mid),visit(mid+DAY,hi)
            require(len(a)+len(b)==page["size"] and set(page["rows"])<=a|b,"overfull membership")
            return a|b
        require(not total.keys() & set(page["rows"]),"overlapping intervals")
        for k in page["rows"]:
            total[k]=(y,str(lo),str(hi))
        return set(page["rows"])
    for lo,hi in dates(y):
        visit(lo,hi)
    require(len(total)==count["size"] and set(count["rows"])<=total.keys(),"annual union")
    print("Roster",y,len(total),flush=True)
    return total


def lookup(src,ids,step,live):
    out = {}
    items = sorted(ids)
    for i in range(0,len(items),old.GROUP):
        batch = items[i:i+old.GROUP]
        phrase = "SRC:"+src+" AND ("+" OR ".join("EXT_ID:"+s for s in batch)+")"
        key = f"{src.lower()}-{step}-{i//old.GROUP:04d}"
        page = request(ROOT,key,address(phrase,"core",old.GROUP),partial(old.extract,src=src),live)
        require(page["size"]==len(page["rows"]),"lookup size")
        for r in page["rows"]:
            require(r["number"] in batch and r["number"] not in out,"lookup membership")
            out[r["number"]]=r
        if (i//old.GROUP+1)%20==0:
            print(src,step,len(out),i+len(batch),len(ids),flush=True)
    print("Retrieved",src,step,len(out),len(items),flush=True)
    return out


def collect(live):
    recovered = prefix()
    bins = {}
    for y in old.YEARS:
        part = annual(y,live)
        require(not bins.keys() & part.keys(),"duplicate years")
        bins.update(part)
    require(recovered.keys()<=bins.keys(),"lost earlier observation")
    current = lookup("MED",bins.keys()-recovered.keys(),1,live)
    articles = recovered | current
    require(articles.keys()==bins.keys(),"incomplete exact publication set")
    for k,(year,left,right) in bins.items():
        row = articles[k]
        require(row["year"]==year and left<=row["date"]<=right,"membership mismatch")
    papers = [articles[k] for k in sorted(articles)]
    wanted = {v for r in papers for v in r["links"]}
    require(wanted,"empty linkage")
    pre = lookup("PPR",wanted,1,live)
    pre.update(lookup("PPR",wanted-pre.keys(),2,live))
    return papers,pre


def run(live=False):
    papers,pre = collect(live)
    receipt = old.receipt(papers,pre)
    log = events(ROOT)
    receipt.update(log=digest(wire(log)), stages=dict(Counter(x["stage"] for x in log)),
                   prefix=digest(wire(events(old.DEST))))
    save(BASE/"dated_collection.json",receipt)
    save(BASE/"dated_log.json",log)
    print(receipt)
    return papers,pre


if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--fetch",action="store_true")
    run(p.parse_args().fetch)
