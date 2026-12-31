"""Reconcile only identifier rosters from the three historical PubMed searches."""
from calendar import monthrange
import http.client
import json
import re
import socket
import sys
import time
import urllib.error
from urllib.parse import urlencode

import catalogue as c
# The frozen frame reader temporarily prioritizes an earlier study's modules.
# Restore resolution here so similarly named tests keep their own namespace.
_original_path = sys.path[:]
try:
    import frame
finally:
    sys.path[:] = _original_path
from catalogue import HERE, PRIVATE, need, pack, new, read, sha

GROUPS = ((1,2),(3,4,5,6),(7,8,9,10,11))
FILES = ("flow-ee98cd211714.json","coverage-20744caa060c.json","transfer/sampling-1977071ed12d.json")
SRC = ("catalogue.py","pilot.py","inventory.py","transfer/acquire.py")
HISTORY = HERE.parent/"section-review"
API = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?"
LOCK = HERE/"abstracts.lock"
TRACE = HERE/"abstracts.jsonl"
REPORT = HERE/"abstracts.json"
FOLDER = PRIVATE/"structured"
MONTHS = tuple(k for g in GROUPS for k in g)
LIMIT = 512*1024


def request(m):
    need(type(m) is int and m in MONTHS)
    end=monthrange(2026,m)[1]
    term=('("protein"[Title/Abstract] OR "proteins"[Title/Abstract]) AND hasstructuredabstract '
          f'AND english[lang] AND 2026/{m:02d}/01:2026/{m:02d}/{end:02d}[crdt] AND 2026[dp]')
    return API+urlencode(dict(db="pubmed",tool="VenusFactoryLiteratureReview",term=term,
                              retmax=9999,retmode="json"))


def commitment(i):
    previous=json.loads(read(HISTORY/FILES[i]))["search" if i==2 else "counts"]
    need(re.fullmatch(r"[a-f0-9]{64}",previous["membership"]))
    return previous["membership"]


def method():
    need(sha(read(frame.REPORT))=="89d863bb3d85a762cd61de637e052cb6002b832d3c58c268743c72a2dd8ba1ed")
    return dict(source=API,months=list(MONTHS),periods=list(map(list,GROUPS)),
                commitments=[commitment(i) for i in range(3)],limit=LIMIT,
                query=[sha(request(m).encode()) for m in MONTHS],
                files=c.hashes(["frame.json","frame.py","catalogue.py","ABSTRACTS.md",
                                "abstracts.py","test_abstracts.py"]),
                earlier={k:sha(read(HISTORY/k)) for k in SRC+FILES})


def ids(raw):
    out=json.loads(raw)["esearchresult"]
    need(not out.get("errorlist") and not out.get("warninglist") and not out.get("ERROR"))
    values=out["idlist"]
    need(type(values) is list and 0<len(values)<9999)
    need(len(values)==int(out["count"])==len(set(values)))
    need(all(type(k) is str and re.fullmatch(r"[1-9][0-9]{0,9}",k) for k in values))
    return sorted(values,key=int)


def fetch(s,m):
    address=request(m)
    slot=f"structured-{m}"
    for i in range(3):
        if s.last is not None:
            s.wait(max(0.,s.last+1.05-time.monotonic()))
        s.note("start",slot=slot,attempt=i+1)
        s.last=time.monotonic()
        try:
            raw=s.fetch(address,LIMIT)
            need(type(raw) is bytes and 0<len(raw)<=LIMIT)
        except Exception as e:
            code=e.code if isinstance(e,urllib.error.HTTPError) else None
            if code is not None:
                e.close()
            s.note("failed",slot=slot,attempt=i+1,error=type(e).__name__,http=code)
            transient=code in c.RETRY or (code is None and isinstance(e,(
                urllib.error.URLError,TimeoutError,ConnectionError,socket.gaierror,
                http.client.IncompleteRead,http.client.RemoteDisconnected)))
            if i==2 or not transient:
                raise
            s.wait(3*(i+1))
        else:
            s.note("received",slot=slot,attempt=i+1,bytes=len(raw),sha256=sha(raw))
            return raw
    raise AssertionError("unreachable")


def path(m):
    return FOLDER/f"{m}.json"


def collect(pin):
    need(not any(f.exists() for f in (TRACE,FOLDER,REPORT)))
    need(FOLDER.resolve()==FOLDER)
    FOLDER.mkdir()
    s=c.Session(TRACE)
    try:
        s.note("plan",digest=pin)
        for m in MONTHS:
            values=ids(fetch(s,m))
            new(path(m),values)
            s.note("identities",month=m,records=len(values),digest=sha(pack(values)))
            print("month",m,len(values),flush=True)
        s.note("complete")
    except BaseException as e:
        s.note("interrupted",error=type(e).__name__)
        raise RuntimeError(type(e).__name__) from None
    finally:
        s.close()


def reconcile(roster,expected):
    need(set(roster)==set(MONTHS) and len(expected)==3)
    summary=[]
    union=set()
    for group,pin in zip(GROUPS,expected,strict=True):
        block={m:roster[m] for m in group}
        found=sha(pack(block))
        for values in block.values():
            need(values==sorted(set(values),key=int) and union.isdisjoint(values))
            union.update(values)
        summary.append(dict(months=list(group),counts=list(map(len,block.values())),
                            previous=pin,retrieved=found,same=found==pin))
    return union,dict(periods=summary,distinct=len(union),complete=all(x["same"] for x in summary))


def verify(pin,build=False):
    plan=method()
    need(read(LOCK)==pack(plan) and sha(read(LOCK))==pin)
    logs=frame.events(read(TRACE),pin)
    roster={}
    for m in MONTHS:
        frame.receive(logs,f"structured-{m}",limit=LIMIT)
        item=next(logs)
        raw=read(path(m))
        values=json.loads(raw)
        need(pack(values)==raw and item["event"]=="identities" and item["month"]==m)
        need(item["digest"]==sha(raw) and item["records"]==len(values))
        need(0<len(values)<9999 and all(re.fullmatch(r"[1-9][0-9]{0,9}",v) for v in values))
        roster[m]=values
    need(next(logs,None) is None and set(FOLDER.iterdir())=={path(m) for m in MONTHS})
    union,summary=reconcile(roster,plan["commitments"])
    summary.update(plan=pin,ledger=sha(read(TRACE)))
    if build:
        new(REPORT,summary)
    need(pack(summary)==read(REPORT))
    print("positions",len(union),"matches",[x["same"] for x in summary["periods"]],
          "report",sha(read(REPORT)))
    return union


def main(args):
    if args==["--plan"]:
        need(not any(f.exists() for f in (TRACE,FOLDER,REPORT)))
        new(LOCK,method())
        print("plan",sha(read(LOCK)))
        return
    need(len(args)==2 and args[0] in ("--collect","--verify"))
    need(read(LOCK)==pack(method()) and sha(read(LOCK))==args[1])
    if args[0]=="--collect":
        collect(args[1])
    verify(args[1],args[0]=="--collect")


if __name__=="__main__":
    main(sys.argv[1:])
