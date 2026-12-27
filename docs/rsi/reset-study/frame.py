"""Reconcile all monthly PubMed identifier sets without looking up any outcomes."""
import argparse
import calendar
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
from http.client import IncompleteRead
import json
from pathlib import Path
from time import sleep
from urllib.parse import urlencode
from urllib.request import urlopen
from xml.etree.ElementTree import ParseError

from scripts.evidence_lab import fetch_mesh_records as source

HERE = Path(__file__).resolve().parent
CACHE = HERE.parents[3]/"reset-validation"
PLAN = "ca1515fc08255a092bfb119da4e9543e28c384b4188a59689a024d14cd65df8e"
YEARS = range(1990,2008)
MIN_PAPERS = 24*564+2500


def require(test, why):
    if not test:
        raise ValueError(why)


def lock():
    require(sha256((HERE/"SAMPLING.md").read_bytes().replace(b"\r\n",b"\n")).hexdigest()==PLAN,
            "unexpected sampling plan")


def query(endpoint, params):
    return source.HOST + endpoint + ".fcgi?" + urlencode(
        dict(db="pubmed",tool="VenusFactory2Bibliometrics",**params))


def fetch(folder, endpoint, params, project):
    """One sequential client, bounded retries and a receipt even on interrupted reads."""
    url = query(endpoint,params)
    for attempt in range(1,5):
        sleep(.7 if attempt==1 else 4*2**(attempt-1))
        event = dict(at=datetime.now(timezone.utc).isoformat(),endpoint=endpoint,
                     request=sha256(url.encode()).hexdigest(),attempt=attempt)
        try:
            with urlopen(url,timeout=75) as handle:
                raw = handle.read()
            event["response"] = sha256(raw).hexdigest()
            record = project(raw)
            event["projected"] = sha256(source.encoded(record)).hexdigest()
            return record
        except (OSError,IncompleteRead,ParseError,KeyError,ValueError) as exc:
            event.update(error=type(exc).__name__,status=getattr(exc,"code",None))
            if attempt==4 or event["status"] in (401,403,404):
                raise
        finally:
            with (folder/"metadata.jsonl").open("ab") as stream:
                stream.write(source.encoded(event))


def period(year,month):
    require(year in YEARS and month in range(13),"outside the locked frame")
    return (f"{year}/{month:02d}/01:{year}/{month:02d}/{calendar.monthrange(year,month)[1]}"
            if month else str(year))


def parameters(year,month):
    return dict(retmode="json",term=source.QUERY.format(period=period(year,month)),
                retmax=9999 if month else 0)


def monthly(folder, year, month, live):
    name = folder/f"{year}-{month:02d}.json"
    label = period(year,month)
    def check(row):
        keys = row["ids"]
        require(row["period"]==label and len(set(keys))==len(keys)==(row["total"] if month else 0),
                "incomplete identifier return")
        require(all(v.isascii() and v.isdecimal() and not v.startswith("0") for v in keys),
                "invalid identifier")
        return row
    if live and not name.exists():
        def project(raw):
            result = json.loads(raw)["esearchresult"]
            return check(dict(period=label,total=int(result["count"]),ids=result["idlist"]))
        source.save(name,source.encoded(fetch(folder,"esearch",parameters(year,month),project)))
    return check(source.read(name))


def annual(folder,year,live=False):
    count = monthly(folder,year,0,live)["total"]
    ids = set().union(*(monthly(folder,year,m,live)["ids"] for m in range(1,13)))
    require(len(ids)==count>0,"monthly union disagrees with annual count")
    return sorted(ids,key=int)


def verify(folder):
    receipts = {}
    failed = Counter()
    for line in (folder/"metadata.jsonl").read_bytes().splitlines():
        event = json.loads(line)
        if event["endpoint"]!="esearch":
            continue
        key = event["request"]
        require(key not in receipts,"search repeated after success")
        if "projected" in event:
            receipts[key] = event["projected"]
        else:
            failed[event.get("error","interrupted")] += 1
    for year in YEARS:
        for m in range(13):
            key = sha256(query("esearch",parameters(year,m)).encode()).hexdigest()
            raw = (folder/f"{year}-{m:02d}.json").read_bytes()
            require(receipts.pop(key,None)==sha256(raw).hexdigest(),"unmatched search receipt")
    require(not receipts,"unexpected search")
    return failed


def run(live=False):
    lock()
    if live:
        CACHE.mkdir(exist_ok=True)
    freq = Counter()
    for year in YEARS:
        keys = annual(CACHE,year,live)
        source.save(CACHE/f"{year}-ids.json",source.encoded(keys))
        freq.update(keys)
        print(year,len(keys),flush=True)
    print("raw annual records",freq.total(),"distinct IDs",len(freq),
          "failed searches",dict(verify(CACHE)),flush=True)
    return freq


if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--collect-ids",action="store_true")
    run(p.parse_args().collect_ids)
