"""Summarize the public-index access logs without retaining search payloads."""
from collections import Counter
import json
from pathlib import Path
import re
import sys

from access import need, pack, sha


def summarize(log):
    events = [json.loads(r) for r in log.splitlines()]
    need(b"".join(pack(r) for r in events)==log)
    starts = Counter()
    done = Counter()
    checkpoints, errors, anomalies = [], [], []
    kinds = Counter()
    totals = Counter()
    for e in events:
        kind = e["event"]
        kinds[kind] += 1
        if kind in ("start","success","failed"):
            label = e["label"]
            need(re.fullmatch("[a-z0-9-]{1,60}", label))
            key = label,e["attempt"]
            if kind=="start":
                starts[key] += 1
            else:
                done[key] += 1
                need(done[key]<=starts[key])
                if kind=="failed":
                    errors.append(e)
        elif kind in ("acquisition_error","error","subdivide"):
            errors.append(e)
        elif kind in ("assigned","lock","sealed","collection"):
            checkpoints.append(e)
        elif kind=="membership":
            need(e["distinct"]+e["exact_repeats"]==e["returned"])
            if e["exact_repeats"]:
                anomalies.append(e)
            if e["stage"].startswith("trial-"):
                totals[str(e["year"])] += e["distinct"]
        else:
            need(kind in ("count","counts","page"))
    need(done==starts)
    return dict(log_digest=sha(log),events=dict(kinds),errors=errors,
                checkpoints=checkpoints,repetitions=anomalies,quarterly_totals=dict(totals))


def check(item,flow):
    n = item["events"]
    need(n["start"]==n["success"]+n.get("failed",0))
    need(len(item["errors"])==sum(n.get(k,0) for k in ("error","acquisition_error","failed","subdivide")))
    need(all(e["event"] in ("error","acquisition_error","failed","subdivide") for e in item["errors"]))
    need(all(v["exact_repeats"]>0 and v["returned"]-v["distinct"]==v["exact_repeats"]
             for v in item["repetitions"]))
    years = [c["year"] for c in flow["panels"]]
    need(len(years)==len(set(years))==7 and years==sorted(years))
    periods = {(y,i,i+2) for y in years for i in (1,4,7,10)}
    totals = Counter()
    for p in flow["search"]:
        y,i,j = p["period"]
        need(p["reported"]==p["returned"]>0)
        periods.remove((y,i,j))
        totals[str(y)] += p["reported"]
    need(not periods and dict(totals)==item["quarterly_totals"])
    pop = flow["population"]
    need(sum(totals.values())==sum(pop["records"].values())+pop["previous_records"])
    cap = flow["capacity"]
    need(cap["advance"]==all(cap["checks"].values()))
    for j, p in enumerate(flow["panels"]):
        ok = (80<=p["score"]<=120 and p["components"]>=60 if j==6
              else p["score"]==24 and p["components"]>=18)
        need(p["usable"]==(ok and p["support"]==12 and 5*p["largest"]<=p["score"]))
    need(cap["checks"]["samples"]==all(c["usable"] for c in flow["panels"]))
    last = item["checkpoints"][-1]
    need(last["event"]=="assigned" and last["advance"]==cap["advance"])
    return sum(totals.values())


if __name__=="__main__":
    p = Path(sys.argv[1])
    value = summarize((p/"events.jsonl").read_bytes())
    total = check(value,json.loads((p/"flow.json").read_bytes()))
    print(total,value["events"],len(value["errors"]),len(value["repetitions"]))
    with Path(sys.argv[2]).open("xb") as out:
        out.write(pack(value))
