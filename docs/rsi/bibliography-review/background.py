"""Acquire reference lists from prespecified older review years only."""
from datetime import datetime, timezone, timedelta
from http.client import IncompleteRead
from urllib.request import Request, urlopen
import json, re, sys, time

import identity_fetch as front
from identity_fetch import PRIVATE, BACKGROUND, pm
import direction
from tally import ROOT, need, wire, digest, protect

PLAN = "49892b4d71bc7ee1b1ec11087fb0010354ad3942930187039a46ffd6b05515be"
CHECK = "779f366dbd4d55e9861f47b7f487e1c26bf23dd6b1d11ac7c66cf34e7318a7bd"
CACHE = PRIVATE / "background"
LOG = CACHE / "requests.jsonl"
PUBLIC = ROOT / "background_requests.json"
FIELDS = set("number year title doi status links duplicates self_link".split())
REASONS = ("absent","unknown_year","different_year","missing_title","unknown_links","covered")


def batches():
    need(digest((ROOT/"GRAPH.md").read_bytes()) == PLAN and
         digest((ROOT/"direction.jsonl").read_bytes()) == CHECK, "graph contract")
    fixed = front.ordered()
    for year in BACKGROUND:
        if year > 2019:
            continue
        ids = list(map(int, fixed[str(year)][:5000]))
        for j in range(0,len(ids),150):
            yield year, ids[j:j+150]


def projection(row, year):
    key = row["pmid"]
    need(direction.valid(key), "number type")
    title, doi, y, items = (row.get(k) for k in ("title","doi","pubYear","citedPmids"))
    need((title is None or type(title) is str) and (doi is None or type(doi) is str) and
         (y is None or type(y) is int) and
         (items is None or type(items) is list and all(map(direction.valid,items))), "field types")
    normalized = pm.normalize(title or "")
    doi = re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", (doi or "").strip().casefold())
    if y is None:
        status = "unknown_year"
    elif y != year:
        status = "different_year"
    elif not normalized:
        status = "missing_title"
    elif items is None:
        status = "unknown_links"
    else:
        status = "covered"
    entries = set(items or [])
    return dict(number=key, year=y, title=pm.fingerprint(normalized), doi=pm.fingerprint(doi),
                links=sorted(entries - {key}), status=status,
                duplicates=len(items or [])-len(entries), self_link=key in entries)


def decode(raw, year, ids):
    obj = json.loads(raw)
    need(type(obj) is dict and "error" not in obj and type(obj.get("data")) is list, "response")
    got = {}
    for item in obj["data"]:
        r = projection(item,year)
        k = r["number"]
        need(k in ids and k not in got, "response coverage")
        got[k] = r
    need(got,"empty batch")
    return [got.get(k,dict(number=k,status="absent")) for k in ids]


def validate(rows, year, ids):
    need([r["number"] for r in rows] == ids, "changed sequence")
    missing = 0
    for i,r in zip(ids,rows,strict=True):
        if r==dict(number=i,status="absent"):
            missing += 1
            continue
        need(set(r)==FIELDS and r["status"] in REASONS[1:], "projection keys")
        values = r["links"]
        need(values == sorted(set(values)) and all(map(direction.valid,values)) and i not in values,
             "link list")
        need(r["status"] != "covered" or r["year"] == year and r["title"], "unverified origin")
        for k in ("title","doi"):
            need(r[k] is None or re.fullmatch("[0-9a-f]{64}",r[k]), "non-anonymous signature")
    return missing


def retrieve(url):
    req = Request(url,headers={"User-Agent":"VenusFactory2Bibliometrics/1"})
    with urlopen(req,timeout=80) as result:
        need(result.status==200 and result.url==url,"source")
        return result.read(16777217)


def batch(year, ids, ledger, live):
    url = direction.address(ids)
    token = digest(url.encode())
    path = CACHE / (token+".json")
    need(not path.is_symlink(), "projection")
    before = [r for r in ledger if r["request"]==token]
    fields = dict(plan=PLAN, request=token, year=year, count=len(ids))
    for i, r in enumerate(before,1):
        need(r["attempt"]==i<=4 and all(r[k]==v for k,v in fields.items()),"receipt")
        if "saved" in r:
            b = path.read_bytes()
            rows = json.loads(b)
            need(i==len(before) and digest(b)==r["saved"] and wire(rows)==b and
                 validate(rows, year, ids)==r["missing"] and r["status"]==200, "projection mismatch")
            return rows
        need("failure" in r and "response" not in r and r["status"] not in (400,401,403,404,429),
             "unresolved request")
    need(live and not path.exists(), "no projection")
    for i in range(len(before),4):
        time.sleep((1,8,20,40)[i])
        r = dict(**fields, utc=datetime.now(timezone.utc).isoformat(), attempt=i+1)
        try:
            raw = retrieve(url)
            r.update(response=digest(raw), status=200, size=len(raw))
            need(len(raw)<=16777216,"large payload")
            records = decode(raw, year, ids)
            missing = validate(records, year, ids)
            data = wire(records)
            protect(path, data)
            r.update(saved=digest(data), missing=missing)
            return records
        except (OSError, IncompleteRead, ValueError, KeyError, TypeError, AttributeError) as exc:
            r.update(failure=type(exc).__name__, status=getattr(exc, "code", r.get("status")))
            if "response" in r or r["status"] in (400,401,403,404,429) or type(exc) is ValueError:
                raise
        finally:
            ledger.append(r)
            with LOG.open("ab") as f:
                f.write(wire(r))
    raise RuntimeError("transfer exhausted")


def collect(live=False):
    need(not any(p.is_symlink() for p in (CACHE,PRIVATE,LOG,PUBLIC)),"path")
    if live:
        CACHE.mkdir(mode=0o700, exist_ok=True)
    plan = list(batches())
    log = list(map(json.loads,LOG.read_bytes().splitlines())) if LOG.is_file() else []
    records = {}
    for i, (y, ids) in enumerate(plan, 1):
        for r in batch(y, ids, log, live):
            need(r["number"] not in records,"duplicate projection")
            records[r["number"]] = (y,r)
        if live and (i==1 or i%10==0):
            print("Completed",i,"of",len(plan),flush=True)
    expected = [digest(direction.address(ids).encode()) for _, ids in plan]
    need([r["request"] for r in log if "saved" in r]==expected and
         {r["request"] for r in log}==set(expected),"batch flow")
    need({p.name for p in CACHE.iterdir()}=={LOG.name}|{s+".json" for s in expected},"files")
    times = [datetime.fromisoformat(r["utc"]) for r in log]
    need(all(b-a >= timedelta(seconds=1) for a,b in zip(times,times[1:])), "spacing")
    need(b"".join(map(wire,log))==LOG.read_bytes(), "log")
    doc = dict(protocol=PLAN, origin=front.SOURCE, direction=CHECK, attempts=log,
               ledger=digest(LOG.read_bytes()), articles=len(records),
               missing=sum(x.get("missing",0) for x in log), batches=len(plan))
    if live:
        protect(PUBLIC, wire(doc))
    need(PUBLIC.read_bytes()==wire(doc), "public output")
    return records


if __name__=="__main__":
    need(sys.argv[1:] in (["--acquire"],["--verify"]),"mode")
    print(len(collect(sys.argv[1]=="--acquire")))
