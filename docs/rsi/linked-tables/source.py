"""One bounded development screen. No model calls or raw article persistence."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date as calendar,datetime,timezone
import hashlib
import json
from pathlib import Path
import re
import sys
import threading
import time
import urllib.error
import urllib.request as req
import urllib.parse as url
import traceback

def sha(raw):
    return hashlib.sha256(raw).hexdigest()


ROOT=Path(__file__).resolve().parent
QUERY='SRC:MED AND OPEN_ACCESS:Y AND LICENSE:"cc by" AND LANG:eng AND TITLE_ABS:"protein" AND HAS_FT:Y AND PUB_YEAR:{} AND RESULTS:"Table"'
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
    with MUTEX,(ROOT/"events.jsonl").open("ab") as f:
        f.write(pack(dict(event=event,utc=datetime.now(timezone.utc).isoformat(),**fields)))


def fetch(path,label):
    global latest
    endpoint=BASE+path
    for i in range(3):
        with CLOCK:
            time.sleep(max(0,latest+.52-time.monotonic()))
            latest=time.monotonic()
        log("start",label=label,attempt=i+1)
        try:
            request=req.Request(endpoint,headers={"User-Agent":"VF2CitationMethods/1.0","Accept-Encoding":"identity"})
            with req.urlopen(request,timeout=50) as response:
                need(response.status==200 and response.geturl()==endpoint)
                raw=response.read(8*1024**2+1)
                need(0<len(raw)<=8*1024**2)
            log("success",label=label,attempt=i+1,n=len(raw),digest=sha(raw))
            return raw
        except Exception as exc:
            if isinstance(exc,urllib.error.HTTPError):
                exc.close()
            code=getattr(exc,"code",None)
            log("failed",label=label,attempt=i+1,kind=type(exc).__name__,code=code)
            if code in (400,401,403,404,410) or i==2:
                raise
            time.sleep(10 if code==429 else 2**i)


def normal(s):
    return "".join(re.findall("[a-z0-9]",(s or "").lower()))


YEARS=(2015,2016,2017)


def records(year,stage):
    items=[]
    total=None
    cursor="*"
    for j in range(50):
        request=url.urlencode(dict(query=QUERY.format(year),format="json",resultType="lite",
                                   pageSize=1000,cursorMark=cursor))
        data=json.loads(fetch("search?"+request,stage+str(year)+"-"+str(j)))
        count=data["hitCount"]
        need(0<count<=25000 and (total is None or total==count))
        total=count
        rows=data.get("resultList",{}).get("result",[])
        items.extend(rows)
        next_page=data.get("nextCursorMark")
        log("page",stage=stage,year=year,page=j,n=len(rows),expected=count,
            cumulative=len(items),more=bool(next_page))
        if len(items)==count or not rows or not next_page or cursor==next_page:
            break
        cursor=next_page
    n=len(items)
    unique=len({row.get("id") for row in items})
    print("search",year,"returned",n,"distinct",unique,"reported",total,flush=True)
    need(n==unique and total*99<=100*n<=total*100 and all(row["source"]=="MED" for row in items))
    mark=[]
    for row in items:
        keys=(row["id"],row.get("pmcid",""),normal(row.get("title")),normal(row.get("doi")))
        mark.append((keys,normal(row.get("journalIssn")),normal(row.get("journalTitle")),
                     row.get("firstPublicationDate",""),year))
    return mark,total


def roster(stage):
    with ThreadPoolExecutor(max_workers=3) as pool:
        pages=list(pool.map(lambda y:records(y,stage),YEARS))
    mark=[m for page,total in pages for m in page]
    seen=Counter((i,x) for ks,*_ in mark for i,x in enumerate(ks) if x)
    valid={}
    for ks,issn,name,date,y in mark:
        if not (all(ks) and re.fullmatch("PMC[0-9]+",ks[1]) and issn and name and
                all(seen[i,x]==1 for i,x in enumerate(ks)) and
                re.fullmatch(str(y)+r"-[0-9]{2}-[0-9]{2}",date)):
            continue
        need(calendar.fromisoformat(date).year==y)
        valid.setdefault((issn,name),{k:[] for k in YEARS})[y].append(ks[1])
    forms=Counter((i,x) for j in valid for i,x in enumerate(j))
    pool={j:v for j,v in valid.items() if all(forms[i,x]==1 for i,x in enumerate(j))}
    min_n=[min(map(len,v.values())) for v in pool.values()]
    metrics=dict(returned=[len(x) for x,t in pages],hits=[t for x,t in pages],digest=sha(pack(sorted(mark))),
                 outlets=len(valid),unambiguous=len(pool),
                 counts={str(k):sum(v>=k for v in min_n) for k in [1,3,5,6,8,10,12,15]})
    return pool,metrics


if __name__=="__main__":
    try:
        summary=roster("frame2")[1]
        log("frame",summary=summary)
        print(summary)
    except BaseException as exc:
        frames=[q.lineno for q in traceback.extract_tb(exc.__traceback__)]
        log("frame_error",kind=type(exc).__name__,frames=frames)
        print(type(exc).__name__,frames)
        raise SystemExit(1) from None
