"""Check NIH's three interface examples. Retain schema and coverage, never values."""
from datetime import datetime, timezone
from hashlib import sha256
from http.client import IncompleteRead
import json
from pathlib import Path
import time
from urllib.error import HTTPError
from urllib.request import urlopen, Request

HERE = Path(__file__).resolve().parent
PIN = "3ce202738e0e29e240e896d078d66c34e3d4bce230508f934cf0725419bdc560"
EXAMPLES = (28968381, 28324054, 23843509)
NEEDED = ("pmid", "pubYear", "citedByPmids", "citedByPmidCount", "citedByPmidsByYear")
ORIGIN = "https://icite.od.nih.gov/api/pubs"
URL = (ORIGIN + "?pmids=" + ",".join(map(str, EXAMPLES)) +
       "&legacy=false&fl=" + ",".join(NEEDED))
LOG = HERE / "probe.jsonl"


def need(ok):
    if not ok:
        raise ValueError("contract")


def digest(raw):
    return sha256(raw).hexdigest()


def categories(entry):
    if not isinstance(entry, (list, dict)):
        return [type(entry).__name__]
    values = entry if type(entry) is list else entry.values()
    return [type(entry).__name__, sorted({type(item).__name__ for item in values})]


def inspect(answer, result):
    if type(answer) is dict:
        result["envelope"] = sorted(name for name in answer if name in ("data", "meta", "count", "version"))
        answer = answer.get("data")
    need(type(answer) is list and len(answer) == len(EXAMPLES))
    need(all(type(x) is dict for x in answer))
    result["properties"] = sorted({k for item in answer for k in NEEDED if k in item})
    result["extra"] = any(set(item)-set(NEEDED) for item in answer)
    result["covered"] = sorted(x.get("pmid", 0) for x in answer) == sorted(EXAMPLES)
    result["shapes"] = [{k:categories(item.get(k)) for k in NEEDED} for item in answer]
    need(result["covered"] and all(set(x) >= set(NEEDED) for x in answer))
    values = [r["citedByPmidsByYear"] for r in answer]
    if all(isinstance(group, list) for group in values):
        expected = ("year", "pmids", "pubYear", "citingPmids", "citedByPmids", "count", "key", "value")
        entries = [r for group in values for r in group if type(r) is dict]
        result["annual_fields"] = sorted({k for r in entries for k in expected if k in r})
        result["other_annual_fields"] = any(set(r)-set(expected) for r in entries)
    elif all(isinstance(group, dict) for group in values):
        result["annual_keys"] = all(s.isascii() and s.isdigit() and len(s) == 4 for d in values for s in d)
        result["annual_lists"] = all(type(v) is list for d in values for v in d.values())
        if result["annual_lists"]:
            result["union"] = all(sorted(k for v in d.values() for k in v) == sorted(x["citedByPmids"])
                                  for d,x in zip(values,answer,strict=True))
    result["valid_counts"] = all(len(set(x["citedByPmids"])) == x["citedByPmidCount"] for x in answer)


def collect():
    need(digest((HERE/"INTERFACE.md").read_bytes()) == PIN and not LOG.exists() and not LOG.is_symlink())
    for attempt in range(1,4):
        time.sleep((1, 6, 20)[attempt-1])
        report = dict(plan=PIN, attempt=attempt, request=digest(URL.encode()),
                      utc=datetime.now(timezone.utc).isoformat())
        try:
            req = Request(URL, headers={"User-Agent":"VenusFactory2Bibliometrics/1"})
            with urlopen(req, timeout=55) as reply:
                report.update(status=reply.status, origin=(reply.url == URL))
                need(reply.status == 200 and report["origin"])
                raw = reply.read(2097153)
            report.update(size=len(raw), response=digest(raw))
            need(len(raw) <= 2097152)
            inspect(json.loads(raw), report)
            return
        except (OSError, IncompleteRead, ValueError, TypeError, KeyError) as error:
            report["failure"] = type(error).__name__
            if isinstance(error, HTTPError):
                report["status"] = error.code
            if ("response" in report or type(error) in (ValueError, TypeError, KeyError)
                    or (isinstance(error, HTTPError) and error.code < 500)):
                raise
        finally:
            with LOG.open("ab") as f:
                f.write((json.dumps(report,sort_keys=True,separators=(",",":"))+"\n").encode())
            print(report)
    raise RuntimeError("Transfer failed")


if __name__ == "__main__":
    collect()
