"""Numerical provenance for public index access and request accounting."""
from collections import Counter
from datetime import datetime
import json
from pathlib import Path
import re
import sys

import frame
from frame import pack, sha, need
from exposure import exposure
import adapter
import collection


def check_collection(flow, summary):
    population = flow["population"]
    months = population["months"]
    need([item["month"] for item in months]==list(range(1,13)))
    totals = sum(r["records"] for r in months)
    need(totals==sum(population["records"].values()))
    need([sum(v["records"] for v in months[i:i+3]) for i in (0,3,6,9)]==summary["census"])
    need(sum(summary["census"])==130325 and flow["pin"]==frame.methods())
    assignment = flow["assignment"]
    n = assignment["selected"]
    need(n==flow["plan"]["selected"])
    need(assignment["outlets"]==population["unambiguous"])
    need(assignment["used"]==12*n)
    need(assignment["candidates"]==n+assignment["insufficient_after_conflicts"])
    need(assignment["articles"]<=population["records"]["kept"])
    need(assignment["screened"]==sum(assignment[k] for k in
                    ("same_day","conflicts","discarded","used")))
    need(assignment["conflicts"]==assignment["across_conflicts"]+assignment["within_conflicts"])
    plan = flow["plan"]
    need(plan["capacity"] and n>=720 and plan["opportunity"]["advance"])
    need(all(plan["opportunity"]["checks"].values()))
    need(plan["groups"]==min(64,(n-240)//24))
    need(240+24*plan["groups"]+plan["remainder"]==n)
    events = summary["events"]
    need(events["start"]==events["success"]+events.get("failed",0))
    need(events["membership"]==12+2*events.get("subdivide",0))
    need(events["count"]==4 and events["assigned"]==events["collection"]==1)
    need(len(summary["errors"])==events.get("failed",0)+events.get("subdivide",0))
    need(all(x["event"] in ("failed","subdivide") for x in summary["errors"]))
    need(all(v["returned"]==v["distinct"]+v["exact_repeats"] for v in summary["repetitions"]))
    start,end = summary["checkpoints"]
    need(start["pin"]==flow["pin"] and end["advance"])
    return totals


def summarize(folder):
    raw = (folder/"events.jsonl").read_bytes()
    data = list(map(json.loads,raw.splitlines()))
    flow = json.loads((folder/"flow.json").read_bytes())
    report = collection.summarize(raw)
    counts = {x["month"]:x["total"] for x in data if x["event"]=="count"}
    report["census"] = [counts[i] for i in (1,4,7,10)]
    by_month = {x["stage"]:x["distinct"] for x in data if x["event"]=="membership"
                and x["stage"].startswith("window-")}
    need(by_month=={"window-"+str(r["month"]):r["records"] for r in flow["population"]["months"]})
    need(report["checkpoints"][-1]["seal"]==sha((folder/"split.lock").read_bytes()))
    check_collection(flow,report)
    return report


def diagnostics(development,flow):
    details = []
    for panel,summary in zip(development,flow["plan"]["opportunity"]["waves"],strict=True):
        info = exposure(panel["train"])
        need(sum(x["exposed"] for x in info.values())==summary["exposed"])
        details.append(info)
    return details


def usage(records,attempts):
    need(len(records)==len({r["case"] for r in records})==39 and len(attempts)==78)
    groups = {"initial":[],"paired":[],"permuted":[],"unaided":[]}
    previous = None
    for turn in range(13):
        entries = records[3*turn:3*turn+3]
        start = attempts[6*turn:6*turn+3]
        end = attempts[6*turn+3:6*turn+6]
        for a,b,v in zip(start,end,entries,strict=True):
            need(a["name"]==b["name"]==v["case"])
            need(a["event"]=="reserved" and b["event"]==v["status"])
            need(a["prompt_digest"]==v["request"] and b["digest"]==sha(pack(v)))
            need(all(re.fullmatch("[a-f0-9]{64}",v[k]) for k in ("request","receipt_digest")))
            need(datetime.fromisoformat(a["utc"])<=datetime.fromisoformat(b["utc"]))
            need(type(v["reconnections"]) is int and v["reconnections"]>=0)
            need(type(v["seconds"]) in (int,float) and v["seconds"]>=0)
            need(all(type(v[k]) is bool for k in ("observed_model","observed_effort")))
            need(v["requested"]=="gpt-6.3-astra" and v["effort"]=="ultra")
            need(not adapter.SERIOUS.intersection(v["issues"]))
            need(v["status"] in ("valid","invalid_expression","failed_delivery"))
            need((v["status"]=="valid")==(v["rule"] is not None))
            observed = v["usage"]
            need(set(observed)==set(adapter.COUNTS))
            need(all(t is None or type(t) is int and t>=0 for t in observed.values()))
            i,o,t,cache,reason = [observed[k] for k in adapter.COUNTS]
            need(None in (i,o,t) or i+o==t)
            need(None in (i,cache) or cache<=i)
            need(None in (o,reason) or reason<=o)
            groups["initial" if turn==0 else v["case"].split("-")[-1]].append(v)
        earliest = min(datetime.fromisoformat(a["utc"]) for a in start)
        need(previous is None or earliest>=previous)
        previous = max(datetime.fromisoformat(b["utc"]) for b in end)
    need([len(v) for v in groups.values()]==[3,12,12,12])
    def total(items):
        values = {}
        for k in adapter.COUNTS:
            column = [v["usage"][k] for v in items]
            values[k] = None if None in column else sum(column)
        return dict(requests=len(items),valid=sum(v["status"]=="valid" for v in items),
                    statuses=dict(Counter(v["status"] for v in items)),
                    usage=values,known_usage={k:sum(v["usage"][k] or 0 for v in items)
                                               for k in adapter.COUNTS},
                    missing_usage={k:sum(v["usage"][k] is None for v in items)
                                   for k in adapter.COUNTS},
                    seconds=sum(v["seconds"] for v in items),
                    reconnections=sum(v["reconnections"] for v in items),
                    observed_model=sum(v["observed_model"] for v in items),
                    observed_effort=sum(v["observed_effort"] for v in items),
                    missing_cost=sum(v["cost_usd"] is None for v in items))
    return dict(all=total(records),groups={k:total(v) for k,v in groups.items()})


if __name__=="__main__":
    folder = Path(sys.argv[1]).resolve()
    output = summarize(folder)
    with (folder/"collection.json").open("xb") as file:
        file.write(pack(output))
    print(output["events"],"repeats",sum(v["exact_repeats"] for v in output["repetitions"]))
    print(sha(pack(output)))
