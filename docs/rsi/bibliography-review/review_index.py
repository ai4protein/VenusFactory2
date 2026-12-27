"""Complete publication-year searches. Keep identifiers private."""
from collections import Counter
from datetime import date, datetime, timezone, timedelta
from http.client import IncompleteRead
from urllib.request import urlopen, Request
import json, re, time, sys

import tally as t
from tally import ROOT, YEARS, NAMES, need, wire, digest, protect


PLAN = "70817de5f71a0df18ead1337d7cab831cd36523bba3b25dc51acf3b3b7ce5030"
PRIVATE = ROOT.parent/"bibliography_private"
INDEX = PRIVATE/"annual"
LOG = INDEX/"attempts.jsonl"
REPORT = ROOT/"search_audit.json"
LIMIT = 9999


def validate(obj, expected):
    ids = obj["ids"]
    need(obj["translation"] == expected, "field rendering")
    need(type(obj["total"]) is int and obj["total"] >= 0 and type(ids) is list and
         len(ids) == min(obj["total"], LIMIT) and len(set(ids)) == len(ids), "coverage")
    need(all(isinstance(s, str) and re.fullmatch("[1-9][0-9]{0,9}",s) for s in ids), "numbers")


def decode(data):
    answer = json.loads(data)
    r = answer["esearchresult"]
    need("error" not in answer and "error" not in r and "ERROR" not in r
         and not any(v for k in ("warninglist", "errorlist") for v in r.get(k, {}).values()), "response")
    return dict(ids=r["idlist"], total=int(r["count"]), translation=r["querytranslation"])


def get(topic, year, first, last, logs, addresses, live):
    segment = () if (first, last) == (date(year,1,1), date(year,12,31)) else (first, last)
    q = t.expression(topic, (year,), *segment)
    expected = t.translation(topic, (year,), *segment)
    url = t.address(q, LIMIT)
    code = digest(url.encode())
    need(code not in addresses, "repeated interval")
    addresses.append(code)
    dest = INDEX / (code+".json")
    prior = [s for s in logs if s["request"] == code]
    header = dict(plan=PLAN, topic=topic, start=first.isoformat(), end=last.isoformat(),
                  request=code, fields=digest(expected.encode()))
    need(not dest.is_symlink(), "unsafe cache")
    for i, receipt in enumerate(prior, 1):
        need(i == receipt["attempt"] <= 4 and all(receipt[k] == v for k, v in header.items()), "order")
        if "saved" in receipt:
            raw = dest.read_bytes()
            obj = json.loads(raw)
            validate(obj, expected)
            need(i == len(prior) and digest(raw) == receipt["saved"] and wire(obj) == raw
                 and (receipt["total"], receipt["returned"], receipt["status"]) ==
                 (obj["total"], len(obj["ids"]), 200), "projection")
            return obj
        need("failure" in receipt and "response" not in receipt and
             receipt.get("status") not in (400,401,403,404,429), "unresolved transfer")
    need(live and not dest.exists(), "missing response")
    for i in range(len(prior), 4):
        time.sleep((1,6,15,32)[i])
        item = dict(**header, attempt=i+1, utc=datetime.now(timezone.utc).isoformat())
        try:
            req = Request(url, headers={"User-Agent":"VenusFactory2Bibliometrics/1"})
            with urlopen(req, timeout=70) as response:
                need(response.status == 200 and response.url == url, "source")
                data = response.read(1200001)
            item.update(status=200, size=len(data), response=digest(data))
            need(len(data) <= 1200000, "size")
            obj = decode(data)
            protect(dest, wire(obj))
            item.update(saved=digest(wire(obj)), total=obj["total"], returned=len(obj["ids"]))
            validate(obj, expected)
            return obj
        except (OSError, IncompleteRead, ValueError, KeyError, TypeError) as error:
            item.update(failure=type(error).__name__, status=getattr(error, "code", item.get("status")))
            if "response" in item or item.get("status") in (400,401,403,404,429) or type(error) is ValueError:
                raise
        finally:
            logs.append(item)
            with LOG.open("ab") as f:
                f.write(wire(item))
    raise RuntimeError("transfer limit")


def union(first, last, fetch):
    root = fetch(first, last)
    if root["total"] <= LIMIT:
        return set(root["ids"])
    need(first < last, "overfull single day")
    mid = first + (last - first)//2
    left = union(first, mid, fetch)
    right = union(mid+timedelta(days=1), last, fetch)
    found = left | right
    need(len(found) == root["total"] and set(root["ids"]) <= found, "split reconciliation")
    return found


def census(live):
    counts = t.run(False)
    need(counts["sufficient"] and digest((ROOT/"IDENTIFIERS.md").read_bytes()) == PLAN, "plan")
    need(not any(p.is_symlink() for p in (PRIVATE, INDEX, LOG, REPORT)), "link")
    if live:
        INDEX.mkdir(mode=0o700, parents=True, exist_ok=True)
    logs = list(map(json.loads, LOG.read_bytes().splitlines())) if LOG.is_file() else []
    addresses = []
    annual = {}
    output = {}
    for topic in NAMES:
        target = counts["inventory"][topic]
        pubs = set()
        for y in YEARS:
            def piece(a, b):
                return get(topic, y, a, b, logs, addresses, live)
            ids = union(date(y,1,1), date(y,12,31), piece)
            need(len(ids) == target["years"][str(y)], "annual count")
            annual[topic,y] = ids
            pubs.update(ids)
            if live:
                print(topic, y, len(ids), len(logs), flush=True)
        need(len(pubs) == target["union"], "seventeen-year union")
        output[topic] = dict(n=len(pubs), identity=digest(wire(sorted(pubs,key=int))))
    times = [datetime.fromisoformat(r["utc"]) for r in logs]
    need(all(b-a >= timedelta(seconds=1) for a,b in zip(times,times[1:])), "spacing")
    need([r["request"] for r in logs if "saved" in r] == addresses and
         {r["request"] for r in logs} == set(addresses), "coverage")
    need({p.name for p in INDEX.iterdir()} == {k+".json" for k in addresses} | {LOG.name}, "directory")
    need(LOG.read_bytes() == b"".join(map(wire, logs)), "ledger")
    summary = dict(plan=PLAN, tallies=digest(t.REPORT.read_bytes()), ledger=digest(LOG.read_bytes()),
                   attempts=logs, successful=len(addresses), unions=output)
    if live:
        protect(REPORT, wire(summary))
    need(REPORT.read_bytes() == wire(summary), "report")
    return annual


BACKGROUND = (2008, 2009, 2010, 2011, 2013, 2015, 2017, 2019, 2021, 2023)
DEVELOPMENT = (2012, 2014, 2016, 2018, 2020)
ASSESSMENT = (2022, 2024)


def role(year):
    need(year in YEARS, "unknown year")
    if year in DEVELOPMENT:
        return "development"
    return "assessment" if year in ASSESSMENT else "background"


def priority(identifier):
    return digest(("review-queue-v1/"+identifier).encode("ascii")), int(identifier)


def screen(annual, previous, probes):
    need(set(annual) == {("proteins",y) for y in YEARS}, "annual coverage")
    need(sorted(BACKGROUND + DEVELOPMENT + ASSESSMENT) == list(YEARS), "year assignment")
    freq = Counter(n for ns in annual.values() for n in ns)
    lists = {}
    cells = {}
    retained = Counter()
    for year in YEARS:
        items = annual["proteins",year]
        counter = Counter()
        available = []
        for i in items:
            if freq[i] > 1:
                phase = "repeated"
            elif any(i in group for group in previous):
                phase = "known"
            elif digest(i.encode()) in probes:
                phase = "probe"
            else:
                phase = "eligible"
                available.append(i)
            counter[phase] += 1
        k = str(year)
        lists[k] = sorted(available, key=priority)
        group = role(year)
        retained[group] += len(available)
        cells[k] = dict(flow=dict(counter), n=len(items), role=group, order=digest(wire(lists[k])))
    multiples = sum(n>1 for n in freq.values())
    need(len(freq) == multiples + sum(cell["n"] - cell["flow"].get("repeated", 0)
                                      for cell in cells.values()), "distinct flow")
    need(sum(retained.values()) == len(set().union(*lists.values())), "role reuse")
    return lists, dict(distinct=len(freq), repeated=multiples, by_year=cells, totals=dict(retained))


if __name__ == "__main__":
    need(sys.argv[1:] in (["--index"], ["--verify"]), "mode")
    groups = census(sys.argv[1] == "--index")
    print("Reconciled cells", len(groups))
