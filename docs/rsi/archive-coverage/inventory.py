"""Public aggregation and numerical checks. No query payloads are needed."""
from collections import Counter
import json
from pathlib import Path
import sys

from library import HERE
import pilot
import sample
from access import need, pack, sha
import collection


def collect(path):
    raw = (path/"events.jsonl").read_bytes()
    info = collection.summarize(raw)
    details = [json.loads(line) for line in raw.splitlines()]
    info["census"] = {str(v["year"]):v["total"] for v in details if v["event"]=="count"}
    info["memberships"] = {v["stage"]:v["distinct"] for v in details if v["event"]=="membership"}
    need(len(info["memberships"])==info["events"]["membership"])
    return info


def check_log(info,flow):
    n = info["events"]
    need(n["start"]==n["success"]+n.get("failed",0))
    need(n["success"]==n["count"]+n["page"])
    need(n.get("error",0)==n.get("acquisition_error",0)==0)
    need(len(info["errors"])==n.get("failed",0)+n.get("subdivide",0))
    need(n["count"]==len(info["census"])==12)
    need(n["membership"]==52+2*n.get("subdivide",0)==len(info["memberships"]))
    for v in info["repetitions"]:
        need(v["exact_repeats"]==v["returned"]-v["distinct"]>0)
    need(len(info["checkpoints"])==2 and info["checkpoints"][0]["pin"]==sample.pin())
    stop = info["checkpoints"][-1]
    need(stop["event"]=="assigned")
    need(stop["advance"]==flow.get("capacity",{}).get("advance",False))
    if not stop["advance"]:
        need(stop["flow"]==sha(pack(flow)))
    for p in flow["search"]:
        year,quarter,_ = p["period"]
        keys = ("fit","repeat") if year in pilot.YEARS else ("archive",)
        for prefix in keys:
            need(info["memberships"][f"{prefix}-{year}-{quarter}"]==p["reported"])


def check_frame(flow):
    need(flow["protocol"]==sample.pin())
    need(len(flow["repeated"])==12 and flow["repeated"]==flow["search"][:12])
    years = pilot.YEARS+sample.YEARS
    periods = {(y,m,m+2) for y in years for m in (1,4,7,10)}
    totals = Counter()
    for p in flow["search"]:
        periods.remove(tuple(p["period"]))
        need(p["reported"]==p["returned"]>0)
        totals[p["period"][0]] += p["reported"]
    need(not periods and set(totals)==set(years))
    pop = flow["population"]
    need(0<=pop["unambiguous"]<=pop["outlets"]<=pop["records"]["kept"])
    need(sum(totals.values())==sum(pop["records"].values()))
    data = flow["allocation"]
    need([v["year"] for v in data["stages"]]==list(sample.YEARS))
    fit = data["pilot"]
    need(fit["year"]=="pilot" and fit["target"]==180 and fit["support"]==0)
    for item in [fit]+data["stages"]:
        need(item["selected"]+item["shortfall"]==item["target"])
        need(item["selected"]==item["score"]+item["support"])
        need(item["candidates"]==item["blocked"]+item["selected"]+item["available"])
        need(all(type(v) is int and v>=0 for k,v in item.items() if k!="year"))
    for item,p in zip(data["stages"],flow["panels"],strict=True):
        n = p["score"]
        need(p["year"]==item["year"] and n==item["score"]==p["components"])
        need(p["largest"]==int(n>0) and p["support"]==item["support"]==min(12,item["selected"]))
        last = item["year"]==sample.TEST
        need(item["target"]==(132 if last else 36))
        need(p["usable"]==((80<=n<=120 if last else n==24) and p["support"]==12))
    eligible = fit["score"]>=60 and all(p["usable"] for p in flow["panels"])
    need(eligible==flow["sample_gate"]==("pilot" in flow))
    need(("capacity" in flow)==(eligible and flow.get("pilot_gate",False)))
    if "capacity" in flow:
        cap = flow["capacity"]
        need(all(cap["checks"].values())==cap["advance"])
        need(len(cap["training"])==3 and sum(sum(x) for x in cap["transitions"])==72)
    return dict(totals)


def check_fit(flow,fit):
    need(sha(pack(fit))==flow["pilot"] and fit["lock"]==pilot.pin())
    n = flow["allocation"]["pilot"]["score"]
    need(len(fit["rows"])==n and fit["groups"]==list(range(n)))
    need(pilot.support(fit["rows"],fit["groups"])==fit["results"])
    need(fit["results"]["advance"]==flow["pilot_gate"])


def audit(root,info):
    flow = json.loads((root/"flow.json").read_bytes())
    totals = check_frame(flow)
    check_log(info,flow)
    if flow["sample_gate"]:
        check_fit(flow,json.loads((root/"pilot.json").read_bytes()))
    if flow.get("capacity",{}).get("advance",False):
        need(sha((root/"split.lock").read_bytes())==info["checkpoints"][-1]["seal"])
    print("Quarterly total",sum(totals.values()),"fit",flow["allocation"]["pilot"]["score"],
          "score sizes",[v["score"] for v in flow["panels"]])
    return flow


if __name__=="__main__":
    path = Path(sys.argv[1])
    info = collect(path)
    audit(path,info)
    with (HERE/"collection.json").open("xb") as f:
        f.write(pack(info))
    print("Events",info["events"],"repetitions",sum(x["exact_repeats"] for x in info["repetitions"]))
