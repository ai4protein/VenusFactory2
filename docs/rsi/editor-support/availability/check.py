"""Check public receipts, optionally also recount the local archive projections."""
from hashlib import sha256
import argparse
from datetime import datetime
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent


def check(condition):
    if not condition:
        raise ValueError("Citation inventory mismatch")


def public():
    report = json.loads((HERE/"counts.json").read_bytes())
    events = [json.loads(x) for x in (HERE/"events.jsonl").read_bytes().splitlines()]
    check(len(events) == 14)
    clocks = [datetime.fromisoformat(x["at"]) for x in events]
    check(clocks == sorted(clocks))
    check(sha256((HERE/"PROTOCOL.md").read_bytes().replace(b"\r\n", b"\n")).hexdigest()
          == report["plan"] == events[8]["plan"])
    check(all(events[i]["status"] == 200 and events[i]["sha256"] == report["archive"]
              and events[i-1]["request"].endswith("/bax040_Supp.zip") for i in (3, 5, 7, 9)))
    check(report["projection"] == events[9]["projection"])
    check(report["title_queries"] == sum(e["requested"] for e in events[10::2]))
    check(report["recovered"] == sum(e["received"] for e in events[11::2]))
    banks = report["banks"]
    check(banks["a"]["pairs"]+banks["b"]["pairs"]-report["both_categories"] == banks["union"]["pairs"])
    for rec in banks.values():
        check(rec["pairs"] == sum(rec["exclusions"].values()))
        previous = rec["questions"]
        for minimum in (1, 3, 6, 9, 18, 36, 90):
            x = rec["at_least"][str(minimum)]
            check(minimum*x["n"] <= rec["exclusions"]["eligible"])
            check(x["n"] <= previous and x["components"] <= x["n"] and x["largest"] <= x["n"])
            check((x["largest"] > 0) == (x["components"] > 0) == (x["n"] > 0))
            previous = x["n"]
    print("Public receipt and arithmetic checks passed")
    return events, report


def private(events, report):
    from independent import verify
    import projection as p
    banks, checksum = p.acquire(False)
    check(checksum == report["projection"])
    ids, names = p.history()
    counts = p.Counter(pid for _, pid in banks["union"])
    needed = sorted((pid for pid, n in counts.items() if n == 1 and pid not in ids), key=int)
    for i in range(2):
        chunk = needed[1000*i:1000*(i+1)]
        check(p.title_keys.old._request_hash(chunk) == events[10+i*2]["request"])
        body = (p.PRIVATE/("page-"+str(i))).read_bytes()
        check(sha256(body).hexdigest() == events[11+i*2]["projection"])
    known = p.titles(needed, False)
    print(verify(banks, ids, names, known, report))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cached", action="store_true")
    args = cli.parse_args()
    logs, result = public()
    if args.cached:
        private(logs, result)
