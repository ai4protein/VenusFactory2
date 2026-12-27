"""Three bibliographic counts only. Never request individual records."""
from datetime import datetime, timezone
from http.client import IncompleteRead
import json
import subprocess
import sys
import time
from urllib.parse import urlencode

import era_census as client
import precision
import refit as f
from refit import digest, require
from era_census import wire

PLAN = "7bbad88abcc69514adab85bd4da2145ca5743d2c2bdbdbc5f3a31875bfa6e82e"
PERIODS = ("1980:1999","2000:2019","1980:2019")
LIMIT = 161 * 6 * 24 + 2500
QUERY = '(("protein"[Title] OR "proteins"[Title]) AND {period}[dp] AND medline[sb]) NOT english[la]'
LEDGER = client.FOLDER.parent/"language_attempts.jsonl"
REPORT = f.HERE/"language.json"


def endpoint(period):
    require(period in PERIODS,"period")
    return client.HOST+"?"+urlencode(dict(db="pubmed",tool="VenusFactory2Bibliometrics",
                                          retmode="json",term=QUERY.format(period=period),retmax=0))


def valid_key(s):
    return type(s) is str and len(s)==64 and all(x in "abcdef0123456789" for x in s)


def check(rows,*,incomplete=False):
    counts = []
    missed = 0
    last = None
    fixed = {"period","request","attempt","transport","utc"}
    for r in rows:
        require(len(counts)<3,"unexpected counts")
        period = PERIODS[len(counts)]
        require(r["period"]==period and r["request"]==digest(endpoint(period).encode()),
                "query binding")
        require(r["transport"] in ("urllib","curl") and type(r["attempt"]) is int
                and r["attempt"]==missed%4+1,"attempt order")
        moment = datetime.fromisoformat(r["utc"])
        require(moment.tzinfo==timezone.utc and (last is None or (moment-last).total_seconds()>=.75),
                "time")
        last = moment
        if "response" in r:
            require(valid_key(r["response"]),"response hash")
        if "count" in r:
            require(set(r)==fixed|{"count","response"} and type(r["count"]) is int
                    and r["count"]>=0,"count event")
            counts.append(r["count"])
            missed = 0
        else:
            require(set(r)-{"response"}==fixed|{"error","status"} and type(r["error"]) is str
                    and r["error"].isidentifier() and (r["status"] is None or
                    type(r["status"]) is int and 100<=r["status"]<=599),"failed event")
            missed += 1
    if incomplete:
        return len(counts),missed
    require(len(counts)==3,"incomplete census")
    first,second,union = counts
    shared = first+second-union
    require(0<=shared<=min(first,second),"impossible union")
    bounds = [first-shared,second-shared]
    return dict(protocol=PLAN,attempts=rows,overlap=shared,available=bounds,
                needed=LIMIT,shortfall=[max(0,LIMIT-x) for x in bounds],
                enough=min(bounds)>=LIMIT)


def collect(ledger):
    require(not ledger.is_symlink(),"linked ledger")
    rows = [] if not ledger.exists() else [json.loads(b) for b in ledger.read_bytes().splitlines()]
    completed,missed = check(rows,incomplete=True)
    for period in PERIODS[completed:]:
        link = endpoint(period)
        for i in range(missed%4,4):
            transport = "curl" if sys.platform=="win32" and i%2 else "urllib"
            time.sleep(.9 if not i else 4*2**i)
            row = dict(period=period,request=digest(link.encode()),transport=transport,
                       attempt=i+1,utc=datetime.now(timezone.utc).isoformat())
            try:
                raw = client.get(link,transport)
                row["response"] = digest(raw)
                result = client.parse(raw,period,0)
                require(not result["ids"],"count only")
                row["count"] = result["total"]
            except (OSError,IncompleteRead,KeyError,ValueError,subprocess.TimeoutExpired) as exc:
                row.update(error=type(exc).__name__,status=getattr(exc,"code",None))
                if i==3 or row["status"] in (401,403,404):
                    raise
            finally:
                with ledger.open("ab") as handle:
                    handle.write(wire(row))
                rows.append(row)
            if "count" in row:
                break
        missed = 0
    return check(rows)


def source():
    require(digest(f.read(f.HERE/"LANGUAGE.md"))==PLAN and
            precision.planning()["successor"]["units"]==161,"plan binding")
    data = f.read(f.HERE/"era_receipts.json")
    require(json.loads(data)["rows"]==json.loads(f.read(f.HERE/"era_census.json"))["unique"],
            "earlier acquisition incomplete")
    return digest(data)


def verify():
    stored = f.read(REPORT)
    obj = json.loads(stored)
    require(wire(dict(earlier=source(),**check(obj["attempts"])))==stored,"changed counts")
    return obj


if __name__=="__main__":
    require(sys.argv[1:] in (["--count-only"],["--replay"]),"mode")
    if sys.argv[1]=="--count-only":
        lock = source()
        require(not REPORT.exists(),"counts closed")
        client.store(REPORT,dict(earlier=lock,**collect(LEDGER)))
    data = verify()
    print([e["count"] for e in data["attempts"] if "count" in e],
          data["overlap"],data["available"],data["shortfall"],len(data["attempts"]))
