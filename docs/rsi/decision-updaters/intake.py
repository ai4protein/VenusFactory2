"""Bounded, single-page Europe PMC intake. No access to article text on replay."""
from collections import Counter, defaultdict
from datetime import date, timedelta
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import time
import traceback
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import build_opener, Request

from filtered import BASE, TOPIC

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent/"program-audits"),str(HERE.parent/"revision-calibration")]
from collect import Direct, audit, day, digest, hashed, need, pack, save, LIMIT, SIZE, TEMPORARY
from title_models import project
del sys.path[:2]

LEDGER = HERE/"ranges.jsonl"
FLAGS = ("hasLabsLinks","hasDbCrossReferences","hasReferences")
EXPECTED = 54935


def spans():
    start = date(2009,1,1)
    end = date(2009,12,31)
    while start<=end:
        yield (start,min(end,start+timedelta(4)),date(2009,1,1),date(2010,12,31))
        start += timedelta(5)


def split(span):
    a,b,c,d = span
    if a<b:
        mid = a+(b-a)//2
        return (a,mid,c,d),(mid+timedelta(1),b,c,d)
    need(c<d)
    mid = c+(d-c)//2
    return (a,b,c,mid),(a,b,mid+timedelta(1),d)


def url(span):
    a,b,c,d = span
    key = TOPIC+f" AND FIRST_PDATE:[{a} TO {b}] AND FIRST_IDATE:[{c} TO {d}]"
    return BASE+urlencode(dict(query=key,pageSize=SIZE,resultType="lite",format="json"))


def write(item):
    audit(item,ledger=LEDGER)


def part(r):
    if (r["ok"] and r["t"] and r["j"] and "2009-01-01"<=r["p"]<="2009-12-31"
            and "2009-01-01"<=r["x"]<="2010-12-31"):
        return int(r["j"],16)%8
    return 7


def matches(p,x,span):
    return all(not v or str(a)<=v<=str(b)
               for v,a,b in ((p,span[0],span[1]),(x,span[2],span[3])))


def reduce_row(item,span):
    key = item.get("id")
    need(item.get("source")=="MED" and item.get("pmid",key)==key
         and type(key) is str and re.fullmatch("[1-9][0-9]{0,8}",key))
    words = re.findall("[a-z0-9]+",(item.get("title") or "").lower())
    title = " ".join(words)
    issn = re.sub("[^a-z0-9]","",(item.get("journalIssn") or "").lower())
    venue = hashed("adapt-issn/"+issn) if re.fullmatch("[0-9]{7}[0-9x]",issn) else ""
    doi = re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)","",
                 (item.get("doi") or "").strip().casefold()).strip()
    pmc = (item.get("pmcid") or "").strip().casefold()
    p,x = day(item.get("firstPublicationDate")),day(item.get("firstIndexDate"))
    row = dict(i=hashed(key),t=hashed(title),j=venue,d=hashed(doi),c=hashed(pmc),p=p,x=x,
               ok=matches(p,x,span) and item.get("isOpenAccess")=="N" and not ({"protein","proteins"} & set(words)))
    group = part(row)
    payload = None
    if group<=4:
        flags = [item.get(k) for k in FLAGS[:2 if group else 3]]
        payload = [project(title)[0],[int(v=="Y") if v in ("Y","N") else None for v in flags]]
    return row,payload


def parse(raw,span):
    obj = json.loads(raw)
    need(not obj.get("error") and not obj.get("errorMessage"))
    n = obj["hitCount"]
    need(type(n) is int and 0<=n<1000000)
    items = obj["resultList"].get("result",[])
    need(type(items) is list and len(items)==min(n,SIZE))
    return dict(total=n,rows=[] if n>SIZE else [reduce_row(v,span) for v in items])


def fetch(opener,span,index,log=write,sleep=time.sleep,parser=parse):
    key = url(span)
    for attempt in range(1,5):
        meta = dict(page=index,stage="request",attempt=attempt,request=hashed(key))
        pause = None
        try:
            sleep(1)
            req = Request(key,headers={"Accept":"application/json","Accept-Encoding":"identity",
                                      "User-Agent":"VenusFactory2-DecisionUpdate/1.0"})
            try:
                response = opener.open(req,timeout=80)
            except HTTPError as error:
                response = error
            with response:
                meta["http"] = response.code
                need(response.geturl()==key)
                if response.code in TEMPORARY:
                    delay = response.headers.get("Retry-After","0")
                    pause = max(2**attempt,int(delay)) if delay.isdigit() else None
                    raise ValueError("Temporary response")
                need(response.code==200)
                raw = response.read(LIMIT+1)
                need(len(raw)<=LIMIT)
                length = response.headers.get("Content-Length")
                if length and int(length)!=len(raw):
                    raise OSError("Incomplete response")
                meta.update(length=len(raw),response=digest(raw))
            block = parser(raw,span)
        except Exception as exc:
            if isinstance(exc,OSError):
                pause = 2**attempt
            if attempt==4 or (pause and pause>120):
                pause = None
            lines = [fr.lineno for fr in traceback.extract_tb(exc.__traceback__) if fr.filename==__file__]
            log(dict(meta,state="failed",kind=type(exc).__name__,retry=pause,lines=lines))
            if pause is None:
                raise RuntimeError("Request stopped") from None
            sleep(pause)
        else:
            log(dict(meta,state="ok",total=block["total"]))
            return block


def assign(rows):
    counts = {k:Counter(r[k] for r in rows if r[k]) for k in "itdc"}
    keep = [r for r in rows if all(counts[k][r[k]]<=1 for k in counts)]
    train = sorted((r["i"] for r in keep if not part(r)),key=lambda i:hashed("adapt-fit/"+i))
    groups = defaultdict(list)
    for row in keep:
        if part(row) in (1,2,3,4):
            groups[row["j"]].append((row["p"],hashed("adapt-time/"+row["i"]),row["i"]))
    return train,{j:[v[2] for v in sorted(g)] for j,g in sorted(groups.items())}


def cache():
    return HERE.parents[3]/"lag-validation"/"decision-updater-input"


def paired(log):
    pages = []
    pending = None
    for r in log:
        if r["stage"]=="request":
            need(pending is None)
            if r["state"]=="ok":
                need(r["http"]==200)
                pending = r
            else:
                need(r["state"]=="failed")
        elif r["stage"]=="slice":
            need(pending and r["state"]=="ok")
            need(all(pending[k]==r[k] for k in ("page","request","total")))
            pages.append(r)
            pending = None
        else:
            need(pending is None and r["stage"] in ("stopped","complete"))
    need(pending is None)
    return pages


def walk(read):
    number = 0
    def visit(span):
        nonlocal number
        number += 1
        n = read(span,number)
        need(type(n) is int and 0<=n<1000000)
        if n>SIZE:
            need(sum(visit(half) for half in split(span))==n)
        return n
    need(sum(visit(s) for s in spans())==EXPECTED)
    return number


def retrieve(folder,live=False,ledger=LEDGER):
    log = [json.loads(line) for line in ledger.read_bytes().splitlines()] if ledger.exists() else []
    pages = paired(log)
    done = [v for v in log if v["stage"]=="complete"]
    need(len(done)==int(not live))
    if live:
        need(ledger==LEDGER)
        folder.mkdir(exist_ok=True)
        opener = build_opener(Direct())
    data = []
    outside = []
    def read(span,index):
        path = folder/f"slice-{index}.json"
        meta = dict(stage="slice",page=index,request=hashed(url(span)))
        if index<=len(pages):
            receipt = pages[index-1]
            need(all(receipt[k]==v for k,v in meta.items()))
            raw = path.read_bytes()
            need(digest(raw)==receipt["digest"])
            block = json.loads(raw)
            need(receipt["total"]==block["total"])
        else:
            need(live and not path.exists())
            block = fetch(opener,span,index)
            write(dict(meta,state="ok",digest=save(path,block),total=block["total"]))
        n = block["total"]
        need(len(block["rows"])==(0 if n>SIZE else n))
        for r,payload in block["rows"]:
            if not matches(r["p"],r["x"],span):
                need(not r["ok"] and payload is None)
                outside.append(index)
        data.extend(block["rows"])
        return n

    number = walk(read)
    need(number>=len(pages) and len(data)==EXPECTED)
    rows = [r for r,payload in data]
    train,dev = assign(rows)
    report = dict(stage="complete",state="ok",records=len(rows),slices=number,
                  repeated={k:sum(n for v,n in Counter(r[k] for r in rows).items()
                                  if v and n>1) for k in "itdc"},
                  outside=len(outside),training=len(train),groups=len(dev),later=sum(map(len,dev.values())),
                  eligible=sum(len(g)>=16 for g in dev.values()),roster=digest(pack([train,dev])))
    if live:
        write(report)
        print(pack(report).decode())
    else:
        from check_roster import check
        check(rows,train,dev)
        need(number==len(pages) and all(done[0][k]==v for k,v in report.items()))
    return data,train,dev


if __name__=="__main__":
    if sys.argv[1:]!=["--collect"]:
        raise SystemExit("Use --collect to start or resume a fresh intake")
    try:
        retrieve(cache(),live=True)
    except Exception as exc:
        info = dict(stage="stopped",state="failed",kind=type(exc).__name__,
                    lines=[fr.lineno for fr in traceback.extract_tb(exc.__traceback__) if fr.filename==__file__])
        write(info)
        print(info)
        raise SystemExit(1)
