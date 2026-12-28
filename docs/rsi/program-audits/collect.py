"""Monthly bibliographic intake for program calibration. No article text on disk."""
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sys
import time
import traceback
import unicodedata
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import build_opener, HTTPRedirectHandler, Request

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"revision-calibration"))
from title_models import project
sys.path.pop(0)

BASE = "https://www.ebi.ac.uk/europepmc/webservices/rest/search?"
QUERY = "SRC:MED AND LANG:eng AND (TITLE_ABS:proteomics OR TITLE_ABS:proteomic OR TITLE_ABS:proteome OR TITLE_ABS:peptide OR TITLE_ABS:peptides OR TITLE_ABS:enzyme OR TITLE_ABS:enzymes OR TITLE_ABS:antibody OR TITLE_ABS:antibodies) NOT (TITLE_ABS:protein OR TITLE_ABS:proteins)"
DATES = {2:28,3:31,4:30,5:31,6:30,7:31}
LIMIT = 12*1024*1024
SIZE = 1000
TEMPORARY = (408,429,500,502,503,504)


class Direct(HTTPRedirectHandler):
    def redirect_request(self,*args):
        return None


def need(ok):
    if not ok:
        raise ValueError("Invalid article projection or receipt")


def digest(b):
    return sha256(b).hexdigest()


def hashed(text):
    return digest(text.encode()) if text else ""


def pack(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def save(path,value):
    raw = pack(value)
    with path.open("xb") as f:
        f.write(raw)
    return digest(raw)


def audit(item,ledger=HERE/"pages.jsonl"):
    with ledger.open("ab") as f:
        f.write(pack(dict(item,utc=datetime.now(timezone.utc).isoformat()))+b"\n")
        f.flush()
        os.fsync(f.fileno())


def query(month):
    return (QUERY+f" AND FIRST_PDATE:[2026-{month:02d}-01 TO 2026-{month:02d}-{DATES[month]}]"
            +" AND FIRST_IDATE:[2026-01-01 TO 2026-11-30]")


def day(value):
    if type(value) is str and re.fullmatch("[0-9]{4}-[0-9]{2}-[0-9]{2}",value):
        try:
            return date.fromisoformat(value).isoformat()
        except ValueError:
            pass
    return ""


def part(row):
    if not row["j"] or not row["t"] or not row["p"] or not row["x"]:
        return None
    if not ("2026-02-01" <= row["p"] <= "2026-07-31"
            and "2026-01-01" <= row["x"] <= "2026-11-30"):
        return None
    residue = int(row["j"],16)%5
    if row["p"]<="2026-03-31" and residue==0:
        return "fit"
    if row["p"]>="2026-04-01" and residue in (1,2):
        return "development"
    return None


def reduce_row(item,month):
    key = item.get("id")
    need(item.get("source")=="MED" and item.get("pmid",key)==key
         and type(key) is str and re.fullmatch("[1-9][0-9]{0,8}",key))
    title = item.get("title") or ""
    venue = item.get("journalTitle") or ""
    doi = item.get("doi") or ""
    t = " ".join(re.findall("[a-z0-9]+",title.lower()))
    j = "".join(c for c in unicodedata.normalize("NFKC",venue).casefold() if c.isalnum())
    d = re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)","",doi.strip().casefold()).strip()
    p,x = day(item.get("firstPublicationDate")),day(item.get("firstIndexDate"))
    need(not p or p.startswith(f"2026-{month:02d}-"))
    row = dict(i=hashed(key),t=hashed(t),d=hashed(d),j=hashed("program-journal-01/"+j) if j else "",
               p=p,x=x)
    payload = None
    if part(row):
        label = item.get("hasTMAccessionNumbers")
        payload = [project(t),int(label=="Y") if label in ("Y","N") else None]
    return row,payload


def parse(raw,month,seen,total,allow_zero=False):
    obj = json.loads(raw)
    need(not obj.get("error") and not obj.get("errorMessage"))
    count = obj["hitCount"]
    if allow_zero and type(count) is int and count==0:
        need(seen==0 and total is None and obj["resultList"] in ({},{"result":[]}))
        return dict(next=None,total=0,rows=[])
    need(type(count) is int and 0<count<1000000 and total in (None,count))
    rows = obj["resultList"]["result"]
    need(type(rows) is list and 0<len(rows)==min(count-seen,SIZE))
    next_key = obj.get("nextCursorMark") if seen+len(rows)<count else None
    need(seen+len(rows)==count or
         (type(next_key) is str and 0<len(next_key)<4000))
    return dict(next=next_key,total=count,rows=[reduce_row(v,month) for v in rows])


def request(opener,month,index,cursor,seen,total,write=audit,sleep=time.sleep,expression=None):
    url = BASE+urlencode(dict(query=expression or query(month),pageSize=SIZE,cursorMark=cursor,
                              resultType="lite",format="json"))
    for attempt in range(1,5):
        meta = dict(month=month,page=index,stage="request",attempt=attempt,request=hashed(url))
        pause = None
        try:
            sleep(1)
            req = Request(url,headers={"Accept":"application/json","Accept-Encoding":"identity",
                                      "User-Agent":"VenusFactory2-ProgramAudit/1.0"})
            try:
                response = opener.open(req,timeout=80)
            except HTTPError as error:
                response = error
            with response:
                meta["http"] = response.code
                need(response.geturl()==url)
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
            body = json.loads(raw)
            reported = body.get("hitCount")
            meta.update(expected=total,found=reported if type(reported) is int and
                        0<=reported<1000000 else None,size=len(body.get("resultList",{}).get("result",[])))
            block = parse(raw,month,seen,total,allow_zero=expression is not None)
        except Exception as exc:
            if isinstance(exc,OSError):
                pause = 2**attempt
            if attempt==4 or (pause and pause>120):
                pause = None
            lines = [fr.lineno for fr in traceback.extract_tb(exc.__traceback__) if fr.filename==__file__]
            write(dict(meta,state="failed",kind=type(exc).__name__,retry=pause,lines=lines))
            if pause is None:
                raise RuntimeError("Request stopped") from None
            sleep(pause)
        else:
            write(dict(meta,state="ok",records=len(block["rows"])))
            return block



def assign(rows):
    counts = {k:Counter(r[k] for r in rows if r[k]) for k in "itd"}
    keep = [r for r in rows if all(counts[k][r[k]]<=1 for k in counts)]
    fit = sorted([r["i"] for r in keep if part(r)=="fit"],
                 key=lambda key:hashed("program-fit-01/"+key))
    later = defaultdict(list)
    for r in keep:
        if part(r)=="development":
            later[r["j"]].append((r["p"],hashed("program-paper-01/"+r["i"]),r["i"]))
    dev = {j:[v[2] for v in sorted(group)] for j,group in sorted(later.items())}
    from check_roster import check
    check(rows,fit,dev)
    return fit,dev


def cache():
    return HERE.parents[3]/"lag-validation"/"program-audits-input"


def materialize(folder,live=False,ledger=HERE/"pages.jsonl"):
    log = [json.loads(l) for l in ledger.read_bytes().splitlines()] if ledger.exists() else []
    pages = [v for v in log if v["stage"]=="page"]
    done = [v for v in log if v["stage"]=="complete"]
    need(len(done)==int(not live))
    if live:
        folder.mkdir(parents=False,exist_ok=True)
        opener = build_opener(Direct())
    data = []
    number = 0
    for month in DATES:
        index,seen,total,cursor = 0,0,None,"*"
        cursors = set()
        while cursor:
            need(cursor not in cursors)
            cursors.add(cursor)
            index += 1
            path = folder/f"{month}-{index}.json"
            meta = dict(stage="page",month=month,page=index,selection=hashed(query(month)+cursor))
            if number<len(pages):
                receipt = pages[number]
                need(all(receipt[k]==v for k,v in meta.items()))
                raw = path.read_bytes()
                need(digest(raw)==receipt["digest"])
                block = json.loads(raw)
                need(receipt["received"]==len(block["rows"]) and receipt["total"]==block["total"])
            else:
                need(live and not path.exists())
                block = request(opener,month,index,cursor,seen,total)
                audit(dict(meta,state="ok",digest=save(path,block),received=len(block["rows"]),
                           total=block["total"]))
            number += 1
            need(total in (None,block["total"]))
            total = block["total"]
            n = len(block["rows"])
            need(n==min(SIZE,total-seen) and n>0)
            data.extend(block["rows"])
            seen += n
            cursor = block["next"]
            need(bool(cursor)==(total>seen))
        need(total==seen)
    need(number>=len(pages))
    rows = [r for r,_ in data]
    fit,dev = assign(rows)
    report = dict(stage="complete",state="ok",records=len(rows),pages=number,
                  missing_doi=sum(not r["d"] for r in rows),
                  repeated={k:sum(n for v,n in Counter(r[k] for r in rows).items()
                                  if v and n>1) for k in "itd"},
                  training=len(fit),groups=len(dev),later=sum(map(len,dev.values())),
                  capacities=dict(sorted(Counter(len(group)//24 for group in dev.values()).items())),
                  roster=digest(pack([fit,dev])))
    if live:
        audit(report)
        print(pack(report).decode())
    else:
        need(number==len(pages) and all(done[0][k]==v for k,v in json.loads(pack(report)).items()))
    return data,fit,dev


if __name__=="__main__":
    if sys.argv[1:]!=["--collect"]:
        raise SystemExit("Use --collect to start or resume a local intake")
    try:
        materialize(cache(),live=True)
    except Exception as exc:
        info = dict(stage="stopped",state="failed",kind=type(exc).__name__,
                    lines=[fr.lineno for fr in traceback.extract_tb(exc.__traceback__) if fr.filename==__file__])
        audit(info)
        print(info)
        raise SystemExit(1)
