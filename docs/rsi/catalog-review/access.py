"""Record acquisition attempts without storing article rows."""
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
QUERY='SRC:MED AND OPEN_ACCESS:Y AND LANG:eng AND TITLE_ABS:"protein" AND PUB_YEAR:{}'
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
            request=req.Request(endpoint,headers={"User-Agent":"VF2CatalogMethods/1.0","Accept-Encoding":"identity"})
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


def census(year):
    request=url.urlencode(dict(query=QUERY.format(year),format="json",resultType="idlist",pageSize=1))
    data=json.loads(fetch("search?"+request,"probe"+str(year)))
    total=data["hitCount"]
    need(type(total) is int and total>0)
    log("count",year=year,total=total)
    print(year,total,flush=True)


if __name__=="__main__":
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(census,[2008,2009,2010,2012,2013,2014,2018,2019,2020,2021]))
