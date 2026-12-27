"""Verify an integer-valued citation mapping on documentation examples only."""
from datetime import datetime, timezone
from http.client import IncompleteRead
from pathlib import Path
import json, time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from probe import HERE, EXAMPLES, URL, ORIGIN, digest, need
from annual import SCHEMA, FIRST

ORIENTATION = "3e63b6c8928b319a588df90c0a642d851adb49ee80beb6ac0d4b447db3c4d2ae"
SECOND = "f089863a757ab0b3e49221dc2beb05083a09f359f670202138e61b1e4824a62f"
LOG = HERE/"orientation.jsonl"
MASK = HERE/"examples_private.json"


def wire(v):
    return (json.dumps(v, sort_keys=True, separators=(",", ":"))+"\n").encode()


def number(v):
    need(type(v) is int and 0 < v < 10**10)
    return v


def links(item):
    data = item["citedByPmidsByYear"]
    incoming = item["citedByPmids"]
    need(type(data) is list and type(incoming) is list)
    ids = {number(i) for i in incoming}
    need(len(ids) == len(incoming) == item["citedByPmidCount"] == len(data))
    result = {}
    for obj in data:
        need(type(obj) is dict and len(obj) == 1)
        (key, year), = obj.items()
        need(key.isascii() and key.isdecimal() and len(key) <= 10 and key[0] != "0")
        k = number(int(key))
        need(k not in result and k in ids)
        need(type(year) is int and 1000 <= year <= datetime.now(timezone.utc).year+1)
        result[k] = year
    return result


def request(url, reason, parse):
    for i in range(3):
        time.sleep((2, 6, 20)[i])
        report = dict(plan=ORIENTATION, attempt=i+1, purpose=reason, request=digest(url.encode()),
                      utc=datetime.now(timezone.utc).isoformat())
        try:
            req = Request(url, headers={"User-Agent":"VenusFactory2Bibliometrics/1"})
            with urlopen(req, timeout=60) as reply:
                report.update(status=reply.status, origin=reply.url == url)
                need(reply.status == 200 and reply.url == url)
                raw = reply.read(2097153)
            report.update(size=len(raw), response=digest(raw))
            need(len(raw) <= 2097152)
            return parse(json.loads(raw), report)
        except (OSError, IncompleteRead, ValueError, TypeError, KeyError) as error:
            report["failure"] = type(error).__name__
            if isinstance(error, HTTPError):
                report["status"] = error.code
            if ("response" in report or type(error) in (ValueError, TypeError, KeyError)
                    or (isinstance(error, HTTPError) and error.code < 500)):
                raise
        finally:
            with LOG.open("ab") as f:
                f.write(wire(report))
            print(report, flush=True)
    raise RuntimeError("Transfer failed")


def inspect(v, report):
    need(report["response"] == json.loads((HERE/"schema.jsonl").read_bytes())["response"])
    data = v["data"]
    need(len(data) == 3 and {r["pmid"] for r in data} == set(EXAMPLES))
    ids = {number(i) for row in data for i in row["citedByPmids"]}
    b = wire(sorted(digest(str(i).encode()) for i in ids | set(EXAMPLES)))
    with MASK.open("xb") as out:
        out.write(b)
    report["exclusions"] = digest(b)
    report["integer_keys_match"] = all({str(i) for i in row["citedByPmids"]} ==
            {key for obj in row["citedByPmidsByYear"] for key in obj} for row in data)
    years = {}
    for row in data:
        for k, y in links(row).items():
            need(years.setdefault(k,y) == y)
    need(0 < len(years) <= 200)
    report["checked_orientation"] = True
    return years


def main():
    for filename, pin in (("probe.jsonl",FIRST), ("schema.jsonl",SECOND), ("SCHEMA.md",SCHEMA),
                          ("ORIENTATION.md",ORIENTATION)):
        need(digest((HERE/filename).read_bytes()) == pin)
    need(not LOG.exists() and not MASK.exists())
    years = request(URL, "orientation", inspect)
    def reconcile(v, report):
        data = v["data"]
        report["all_years_known"] = all(type(r.get("pubYear")) is int for r in data)
        report["complete"] = len(data) == len(years) and {r["pmid"] for r in data} == years.keys()
        report["matched"] = {number(r["pmid"]):r.get("pubYear") for r in data} == years
        need(report["all_years_known"] and report["complete"] and report["matched"])
    url = ORIGIN+"?pmids="+",".join(map(str, sorted(years)))+"&legacy=false&fl=pmid,pubYear"
    request(url, "direct_years", reconcile)


if __name__ == "__main__":
    main()
