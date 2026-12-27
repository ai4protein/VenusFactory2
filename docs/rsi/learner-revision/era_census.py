"""Identifier-only PubMed census for a predefined period. One client at a time."""
import calendar
from collections import Counter
from datetime import date, datetime, timezone, timedelta
from http.client import IncompleteRead
import json
import subprocess
import sys
import time
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import refit as f
from refit import digest, require

HOST = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
QUERY = '("protein"[Title] OR "proteins"[Title]) AND english[la] AND {period}[dp] AND medline[sb]'
FOLDER = f.HERE.parents[3]/"earlier-validation"/"identifiers"
YEARS = range(1980,1990)
PLAN = "56ccaa7fc642a0db4a48580536ec1324575106931202b1e9d21e490dfcc996bc"


def wire(obj):
    return (json.dumps(obj,allow_nan=False,sort_keys=True,separators=(",",":"))+"\n").encode()


def store(path,obj):
    data = wire(obj)
    if path.exists():
        require(not path.is_symlink() and path.read_bytes()==data, "existing data differ")
    else:
        with path.open("xb") as handle:
            handle.write(data)


def link(period,limit):
    return HOST+"?"+urlencode(dict(db="pubmed",tool="VenusFactory2Bibliometrics",retmode="json",
                                   term=QUERY.format(period=period),retmax=limit))


def parse(raw,period,limit):
    reply = json.loads(raw)
    require("error" not in reply,"search service error")
    hit = reply["esearchresult"]
    require(not hit.get("errorlist") and not hit.get("ERROR"), "invalid search")
    count = int(hit["count"])
    items = hit["idlist"]
    require(count>=0 and type(items) is list and len(items)==min(count,limit), "response size")
    require(all(type(k) is str and k.isascii() and k.isdecimal() and k[0]!="0" for k in items),
            "invalid identifier")
    require(len(set(items))==len(items),"duplicate return")
    return dict(period=period,total=count,ids=sorted(items,key=int))


def get(url,transport):
    if transport=="urllib":
        with urlopen(Request(url,headers={"User-Agent":"VenusFactory2Bibliometrics/1"}),
                     timeout=65) as response:
            require(response.status==200 and response.geturl()==url,"unexpected response")
            return response.read()
    # Same HTTPS request using the operating system trust store on Windows.
    result = subprocess.run(["curl.exe","--max-time","70","--silent","--show-error","--fail",
                             "--write-out","%{http_code}",url],capture_output=True,timeout=78)
    status = int(result.stdout[-3:]) if result.stdout[-3:].isdigit() else 0
    if status>=400:
        raise HTTPError(url,status,"HTTP failure",None,None)
    if result.returncode or status!=200:
        raise ConnectionError("curl transfer")
    return result.stdout[:-3]


def fetch(period,limit,folder,live):
    key = digest(link(period,limit).encode())
    path = folder/(key+".json")
    if path.exists():
        require(path.is_file() and not path.is_symlink(),"invalid path")
        data = json.loads(path.read_bytes())
        check = parse(wire({"esearchresult":{"count":data["total"],"idlist":data["ids"]}}),
                      period,limit)
        require(check==data and path.read_bytes()==wire(data),"cache drift")
        return data
    require(live,"missing projection")
    for attempt in range(4):
        time.sleep(.8 if not attempt else 4*2**attempt)
        transport = "urllib" if attempt in (0,2) or sys.platform!="win32" else "curl"
        entry = dict(request=key,period=period,limit=limit,attempt=attempt+1,client=transport,
                     utc=datetime.now(timezone.utc).isoformat())
        try:
            raw = get(link(period,limit),transport)
            entry["response"] = digest(raw)
            data = parse(raw,period,limit)
            store(path,data)
            entry.update(content=digest(wire(data)),count=data["total"])
            return data
        except (OSError,IncompleteRead,KeyError,ValueError,subprocess.TimeoutExpired) as exc:
            entry.update(failure=type(exc).__name__,status=getattr(exc,"code",None))
            if entry["status"] in (401,403,404) or attempt==3:
                raise
        finally:
            with (folder/"requests.jsonl").open("ab") as log:
                log.write(wire(entry))


def interval(start,end,request):
    require(start.year==end.year and start.year in YEARS and start<=end,"locked dates")
    key = start.strftime("%Y/%m/%d")+":"+end.strftime("%Y/%m/%d")
    obj = request(key,9999)
    if obj["total"]<=9999:
        return set(obj["ids"])
    require(start<end,"oversized day")
    pivot = start+(end-start)//2
    left = interval(start,pivot,request)
    right = interval(pivot+timedelta(days=1),end,request)
    require(len(left|right)==obj["total"],"split count")
    return left|right


def annual(y,request):
    require(y in YEARS,"period")
    expected = request(str(y),0)["total"]
    parts = [interval(date(y,m,1),date(y,m,calendar.monthrange(y,m)[1]),request)
             for m in range(1,13)]
    keys = set.union(*parts)
    require(len(keys)==expected, "monthly and annual mismatch")
    return sorted(keys,key=int),sum(map(len,parts))-len(keys)


def census(live=False,folder=FOLDER):
    require(digest(f.read(f.HERE/"ERA.md"))==PLAN,"inventory plan")
    if live:
        folder.mkdir(mode=0o700,parents=True,exist_ok=True)
    require(folder.is_dir() and not folder.is_symlink(),"missing folder")
    all_keys, recs, completed = {},{},{}
    def query(period,limit):
        obj = fetch(period,limit,folder,live)
        completed[digest(link(period,limit).encode())] = digest(wire(obj))
        return obj
    for year in YEARS:
        keys,repeats = annual(year,query)
        all_keys[year] = keys
        recs[str(year)] = dict(size=len(keys),duplicates_within_year=repeats,
                              roster=digest(wire(keys)))
        if live:
            print(year,len(keys),repeats,flush=True)
    attempts = [json.loads(row) for row in (folder/"requests.jsonl").read_bytes().splitlines()]
    successes = [r for r in attempts if "content" in r]
    require(len(successes)==len(completed) and
            {r["request"]:r["content"] for r in successes}==completed,"attempt accounting")
    counts = Counter(k for keys in all_keys.values() for k in keys)
    for y,keys in all_keys.items():
        recs[str(y)]["excluded_multiple_years"] = sum(counts[k]>1 for k in keys)
    return all_keys,dict(protocol=PLAN,annual=recs,unique=len(counts),observations=counts.total(),
                         multiple=sum(n>1 for n in counts.values()),requests=attempts)


if __name__=="__main__":
    require(sys.argv[1:] in (["--collect"],["--verify-private"]), "mode")
    ids, report = census(sys.argv[1:]==["--collect"])
    out = f.HERE/"era_census.json"
    if sys.argv[1:]==["--collect"]:
        store(out,report)
    else:
        require(f.read(out)==wire(report),"receipt archive")
    print(report["unique"],report["multiple"],len(report["requests"]))
