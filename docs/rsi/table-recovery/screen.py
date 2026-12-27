"""One bounded development screen. No model calls or raw article persistence."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import re
import sys
import threading
import time
import urllib.request as req
import urllib.parse as url
import traceback

import passages as p
from passages import sha
ROOT=Path(__file__).resolve().parent
QUERY='SRC:MED AND OPEN_ACCESS:Y AND LICENSE:"cc by" AND LANG:eng AND TITLE_ABS:"protein" AND HAS_FT:Y AND PUB_YEAR:2011 AND RESULTS:"Table 3"'
BASE="https://www.ebi.ac.uk/europepmc/webservices/rest/"
MUTEX=threading.Lock()
CLOCK=threading.Lock()
latest=0.


def need(x):
    if not x:
        raise ValueError("Invariant")


def pack(v):
    return (json.dumps(v,separators=(",",":"),sort_keys=True,allow_nan=False)+"\n").encode()


def log(event,**fields):
    with MUTEX,(ROOT/"fetch.jsonl").open("ab") as f:
        f.write(pack(dict(event=event,utc=datetime.now(timezone.utc).isoformat(),**fields)))


def fetch(path,label):
    global latest
    endpoint=BASE+path
    for i in range(3):
        with CLOCK:
            time.sleep(max(0,latest+.55-time.monotonic()))
            latest=time.monotonic()
        log("start",label=label,attempt=i+1)
        try:
            request=req.Request(endpoint,headers={"User-Agent":"VF2CitationMethods/1.0","Accept-Encoding":"identity"})
            with req.urlopen(request,timeout=40) as response:
                need(response.status==200 and response.geturl()==endpoint)
                raw=response.read(8*1024**2+1)
                need(0<len(raw)<=8*1024**2)
            log("success",label=label,attempt=i+1,n=len(raw),digest=sha(raw))
            return raw
        except Exception as exc:
            code=getattr(exc,"code",None)
            log("failed",label=label,attempt=i+1,kind=type(exc).__name__,code=code)
            if code in (400,401,403,404,410) or i==2:
                raise
            time.sleep(10 if code==429 else 2**i)


def normal(s):
    return "".join(re.findall("[a-z0-9]",(s or "").lower()))


def roster(stage):
    items=[]
    total=None
    cursor="*"
    for j in range(12):
        request=url.urlencode(dict(query=QUERY,format="json",resultType="lite",pageSize=500,cursorMark=cursor))
        data=json.loads(fetch("search?"+request,stage+str(j)))
        count=data["hitCount"]
        need(0<count<=6000 and (total is None or total==count))
        total=count
        items.extend(data["resultList"]["result"])
        if len(items)==count:
            break
        cursor=data["nextCursorMark"]
    need(total==len(items) and all(row["source"]=="MED" for row in items))
    need(len({row["id"] for row in items})==total)
    mark=[]
    for row in items:
        keys=(row["id"],row.get("pmcid",""),normal(row.get("title")),normal(row.get("doi")))
        mark.append((keys,normal(row.get("journalIssn"))))
    seen=Counter((i,x) for ks,_ in mark for i,x in enumerate(ks) if x)
    choices=[(ks[1],journal) for ks,journal in mark if all(ks[:3]) and journal and
             re.fullmatch("PMC[0-9]+",ks[1]) and all(seen[i,x]==1 for i,x in enumerate(ks) if x)]
    need(len(choices)>=256)
    choices.sort(key=lambda v:sha(("review-256-v1/"+v[0]).encode("ascii")))
    return choices[:256],dict(total=total,eligible=len(choices),digest=sha(pack(sorted(mark))))


def single(index,item):
    article,journal=item
    try:
        raw=fetch(article+"/fullTextXML",index)
    except Exception as exc:
        log("unavailable",label=index,kind=type(exc).__name__)
        return "unavailable",{},None
    try:
        return p.parse(raw,article)
    except p.ET.ParseError as exc:
        log("malformed",label=index,kind=type(exc).__name__)
        return "malformed",{},None


def main(pins):
    methods=["PLAN.md","passages.py","screen.py","report.py"]
    actual={name:sha((ROOT/name).read_bytes()) for name in methods}
    need(list(actual.values())==pins)
    with (ROOT/"screen.reserved").open("xb") as f:
        f.write(pack(actual))
    log("reserved",methods=actual)
    sample,search=roster("pre")
    print("selected",len(sample),search,flush=True)
    docs=[]
    journals={}
    reasons=Counter()
    paras=Counter()
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures=[pool.submit(single,i,v) for i,v in enumerate(sample)]
        for i,job in enumerate(futures,1):
            reason,counts,row=job.result()
            reasons[reason]+=1
            paras.update(counts)
            if row:
                j=sample[i-1][1]
                docs.append(dict(j=journals.setdefault(j,len(journals)),**row))
            if i%32==0:
                print("processed",i,flush=True)
    need(roster("post")==(sample,search))
    events=Counter(json.loads(line)["event"] for line in (ROOT/"fetch.jsonl").read_bytes().splitlines())
    record=dict(sources=actual,search=search,articles=dict(reasons),paragraphs=dict(paras),
                documents=docs,events=dict(events))
    raw=pack(record)
    pin=sha(raw)
    with (ROOT/"screen.json").open("xb") as f:
        f.write(raw)
    log("sealed",digest=pin)
    print("SEALED",pin,reasons,paras,len(journals),events)


if __name__=="__main__":
    try:
        main(sys.argv[1:])
    except BaseException as exc:
        frames=[q.lineno for q in traceback.extract_tb(exc.__traceback__)]
        log("abort",kind=type(exc).__name__,frames=frames)
        print(type(exc).__name__,frames,flush=True)
        raise SystemExit(1) from None
