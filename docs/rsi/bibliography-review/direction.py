"""Verify iCite reference orientation on previously excluded examples only."""
from collections import Counter
from datetime import datetime, timezone
from http.client import IncompleteRead
import json, re, time
from urllib.request import Request, urlopen

from tally import ROOT, digest, wire, need

DOC = "d7e32e7e894d0363c193fbdb502529ae3e4ea71f0b3224edca32b477141ca18f"
PREVIOUS = "fa5c901f38b973e08deca21dbe0883b70e5c61b4442ba725d082c5398662b96d"
EXCLUDED = "073e8c3d627473e16e69aab67695901c54ae80dcc1d03394995c2e5fa145855e"
EXAMPLES = (28968381,28324054,23843509)
HOST = "https://icite.od.nih.gov/api/pubs"
INCOMING = "pmid,pubYear,citedByPmids,citedByPmidCount,citedByPmidsByYear"
FIELDS = "pmid,pubYear,title,doi,citedPmids"
LOG = ROOT/"direction.jsonl"


def valid(n):
    return type(n) is int and 0 < n < 10**10


def address(ids, fields=FIELDS):
    need(1 <= len(ids) <= 150 and len(set(ids)) == len(ids) and all(map(valid, ids)), "request")
    need(fields in (FIELDS,INCOMING), "unexpected fields")
    return HOST+"?pmids="+",".join(map(str,ids))+"&legacy=false&fl="+fields


def incoming(data, row):
    need(row["response"] == PREVIOUS and {v["pmid"] for v in data} == set(EXAMPLES), "examples")
    pairs = {(source, r["pmid"]) for r in data for source in r["citedByPmids"]}
    ids = sorted(set(EXAMPLES) | {u for u,_ in pairs})
    need(digest(wire(sorted(digest(str(i).encode()) for i in ids))) == EXCLUDED, "exposure")
    row["excluded"] = len(ids)
    return ids, pairs


def request(ids, fields, inspect):
    url = address(ids,fields)
    for index in range(4):
        time.sleep((1,6,15,32)[index])
        row = dict(protocol=DOC, request=digest(url.encode()), n=len(ids),
                   attempt=index+1, utc=datetime.now(timezone.utc).isoformat())
        try:
            req = Request(url, headers={"User-Agent":"VenusFactory2Bibliometrics/1"})
            with urlopen(req, timeout=75) as response:
                need(response.url == url and response.status==200, "origin")
                raw = response.read(16777217)
            row.update(response=digest(raw),status=200,size=len(raw))
            need(len(raw)<=16777216, "response")
            results = json.loads(raw)["data"]
            need(type(results) is list and len(results) == len(ids) and
                 {r["pmid"] for r in results} == set(ids), "identity")
            return inspect(results, row)
        except (ValueError, TypeError, KeyError, OSError, IncompleteRead) as exc:
            row.update(failure=type(exc).__name__, status=getattr(exc,"code",row.get("status")))
            if "response" in row or row["status"] in (400,401,403,404,429) or type(exc) is ValueError:
                raise
        finally:
            with LOG.open("ab") as f:
                f.write(wire(row))
            print(row,flush=True)
    raise RuntimeError("transfer limit")


def check():
    need(digest((ROOT/"DIRECTION.md").read_bytes())==DOC and not LOG.exists() and not LOG.is_symlink(), "lock")
    ids, pairs = request(EXAMPLES, INCOMING, incoming)
    def assess(data, row):
        row["fields"] = {k:dict(Counter(type(v.get(k)).__name__ for v in data)) for k in FIELDS.split(",")}
        row["presence"] = {k:sum(k in r for r in data) for k in FIELDS.split(",")}
        row["lists"] = all(isinstance(x.get("citedPmids"),list) and
                           all(map(valid,x["citedPmids"])) for x in data)
        need(row["lists"], "schema")
        row["unique"] = all(len(set(x["citedPmids"]))==len(x["citedPmids"]) for x in data)
        seen = {(r["pmid"],item) for r in data for item in r["citedPmids"] if item in EXAMPLES}
        row["reciprocal"] = seen == pairs
        row["missing"] = len(pairs-seen)
        row["additional"] = len(seen-pairs)
        need(row["reciprocal"], "orientation")
    request(ids, FIELDS, assess)


if __name__=="__main__":
    check()
