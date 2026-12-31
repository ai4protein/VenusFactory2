"""Bounded public bibliography requests. Persist counts and content checksums only."""
from datetime import datetime,timezone
import hashlib
import http.client
import json
from pathlib import Path
import re
import socket
import sys
import time
import urllib.error
from urllib.parse import urlencode
import urllib.request

HERE = Path(__file__).resolve().parent
PRIVATE = HERE.parents[3] / "reference-material23"
QUERY = ('SRC:MED AND OPEN_ACCESS:Y AND LICENSE:"cc by" AND HAS_FT:Y AND HAS_REFLIST:Y '
         'AND LANG:eng AND PUB_TYPE:"Review" AND (TITLE:"protein" OR TITLE:"proteins") '
         'AND FIRST_PDATE:[{0}-01-01 TO {0}-12-31]')
YEARS = (2023,2024,2025,2026)
API = "https://www.ebi.ac.uk/europepmc/webservices/rest/"
RETRY = (500,502,503,504)
SOURCES = ("PILOT.md","catalogue.py","test_catalogue.py")


def need(ok, detail="unverified input"):
    if not ok:
        raise ValueError(detail)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pack(obj):
    return (json.dumps(obj,sort_keys=True,ensure_ascii=True,allow_nan=False,separators=(",",":"))+"\n").encode()


def read(p):
    need(p.resolve()==p and p.is_file())
    return p.read_bytes()


def new(p,obj):
    need(p.resolve()==p)
    with p.open("xb") as f:
        f.write(pack(obj))


def instant():
    return datetime.now(timezone.utc).isoformat()


def hashes(paths):
    return {k:sha(read(HERE/k)) for k in paths}


def plans():
    return dict(code=hashes(SOURCES),years=list(YEARS),query=QUERY,service=API,
                min_spacing=1,timeout=50,attempts=3,purpose="index counts only")


def search(year, cursor=None):
    need(type(year) is int and year in YEARS)
    q=dict(query=QUERY.format(year),format="json",resultType="idlist",pageSize=1)
    if cursor is not None:
        need(isinstance(cursor,str) and 0<len(cursor)<=2048)
        q.update(resultType="lite",pageSize=1000,cursorMark=cursor)
    return "search?"+urlencode(q)


class LocalOnlyRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        raise urllib.error.HTTPError(req.full_url,code,"redirect",headers,fp)


def get_public_bytes(url,limit):
    request=urllib.request.Request(url,headers={
        "User-Agent":"VenusFactory2-Literature-Validation/1.0","Accept-Encoding":"identity"})
    with urllib.request.build_opener(LocalOnlyRedirect).open(request,timeout=50) as answer:
        need(answer.status==200 and answer.geturl()==url,"response")
        data=answer.read(limit+1)
        need(0<len(data)<=limit,"response length")
        if answer.headers.get("Content-Length") is not None:
            need(len(data)==int(answer.headers["Content-Length"]),"partial response")
    return data


class Session:
    def __init__(self,path,opener=get_public_bytes,wait=time.sleep):
        need(path.resolve()==path)
        self.f=path.open("xb",buffering=0)
        self.fetch=opener
        self.wait=wait
        self.last=None
        self.events=0

    def note(self,status,**obj):
        obj.update(event=status,utc=instant(),index=self.events)
        line=pack(obj)
        need(self.f.write(line)==len(line))
        self.events+=1

    def close(self):
        self.f.close()

    def obtain(self,path,slot,missing=False,limit=8*1024**2):
        need(re.fullmatch(r"[a-z]+(?:-[0-9]+){1,3}",slot))
        need(0<limit<=16*1024**2)
        need(bool(re.fullmatch(r"PMC[0-9]+/fullTextXML",path)) or
             (path.startswith("search?query=") and not re.search(r"[\r\n#]",path)))
        for i in range(3):
            if self.last is not None:
                self.wait(max(0.,self.last+1.05-time.monotonic()))
            self.note("start",slot=slot,attempt=i+1)
            self.last=time.monotonic()
            try:
                data=self.fetch(API+path,limit)
                need(type(data) is bytes and 0<len(data)<=limit)
            except Exception as exc:
                code=exc.code if isinstance(exc,urllib.error.HTTPError) else None
                if isinstance(exc,urllib.error.HTTPError):
                    exc.close()
                detail=type(exc.reason).__name__ if isinstance(exc,urllib.error.URLError) else None
                self.note("failed",slot=slot,attempt=i+1,error=type(exc).__name__,detail=detail,http=code)
                if missing and code in (404,410):
                    return None
                transient=code in RETRY or (code is None and isinstance(exc,(
                    urllib.error.URLError,TimeoutError,ConnectionError,socket.gaierror,
                    http.client.IncompleteRead,http.client.RemoteDisconnected)))
                if i==2 or not transient:
                    raise
                self.wait(3*(i+1))
            else:
                self.note("received",slot=slot,attempt=i+1,bytes=len(data),sha256=sha(data))
                return data
        raise AssertionError("unreachable")


def count_page(raw,year):
    doc=json.loads(raw)
    n=doc["hitCount"]
    need(type(n) is int and 0<=n<=100000)
    need(doc["request"]["queryString"]==QUERY.format(year))
    need(doc["request"]["resultType"].lower()=="idlist")
    need(len(doc.get("resultList",{}).get("result",[]))==int(n>0))
    return n


def get_counts(pin):
    lock=HERE/"calendar.lock"
    need(read(lock)==pack(plans()) and sha(read(lock))==pin)
    path=HERE/"calendar.jsonl"
    summary=HERE/"calendar.json"
    need(not summary.exists())
    s=Session(path)
    counts={}
    try:
        s.note("plan",digest=pin)
        for year in YEARS:
            value=count_page(s.obtain(search(year),"count-"+str(year),limit=32768),year)
            counts[str(year)]=value
            s.note("count",year=year,hits=value)
            print(year,"index hits",value,flush=True)
        s.note("complete")
    except BaseException as e:
        s.note("interrupted",error=type(e).__name__)
        raise RuntimeError(type(e).__name__) from None
    finally:
        s.close()
    new(summary,dict(counts=counts,ledger=sha(read(path)),plan=pin))


def verify(pin):
    need(read(HERE/"calendar.lock")==pack(plans()) and sha(pack(plans()))==pin)
    ledger=read(HERE/"calendar.jsonl")
    logs=[json.loads(x) for x in ledger.splitlines()]
    need(b"".join(map(pack,logs))==ledger)
    need([z["index"] for z in logs]==list(range(len(logs))))
    whens=[datetime.fromisoformat(z["utc"]) for z in logs]
    need(all(t.tzinfo is not None for t in whens) and whens==sorted(whens))
    need(logs[0]["event"]=="plan" and logs[0]["digest"]==pin)
    need(logs[-1]["event"]=="complete")
    times=[t for t,z in zip(whens,logs) if z["event"]=="start"]
    need(all((b-a).total_seconds()>=1 for a,b in zip(times,times[1:])))
    cursor=1
    values={}
    for year in YEARS:
        for i in range(3):
            a,b=logs[cursor:cursor+2]
            cursor+=2
            need(a["event"]=="start" and a["slot"]==b["slot"]=="count-"+str(year))
            need(a["attempt"]==b["attempt"]==i+1)
            if b["event"]=="received":
                need(re.fullmatch("[0-9a-f]{64}",b["sha256"]) and 0<b["bytes"]<=32768)
                break
            need(b["event"]=="failed" and b["http"] in (*RETRY,None) and i!=2)
        item=logs[cursor]
        cursor+=1
        need(item["event"]=="count" and item["year"]==year and type(item["hits"]) is int)
        values[str(year)]=item["hits"]
    need(cursor==len(logs)-1)
    need(read(HERE/"calendar.json")==pack(dict(counts=values,ledger=sha(ledger),plan=pin)))
    print("verified counts",values,"requests",len(times))


if __name__=="__main__":
    if sys.argv[1:]==["--plan"]:
        new(HERE/"calendar.lock",plans())
        print(sha(pack(plans())))
    elif len(sys.argv)==3 and sys.argv[1] in ("--count","--verify"):
        (get_counts if sys.argv[1]=="--count" else verify)(sys.argv[2])
    else:
        raise SystemExit("choose --plan, --count PIN or --verify PIN")
