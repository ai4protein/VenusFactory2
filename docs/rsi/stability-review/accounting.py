"""Audit denominators before making the count blocks public."""
from collections import Counter
import json
from pathlib import Path
import sys

import seasons
import collection
from access import need, pack, sha

STOP = "496d9d132ca22ec96c9eb33dca95cc8705e1e70a5fc0dfc3677627b19570015c"


def population(flow, summary, assigned):
    events = summary["events"]
    need(events["start"] == events["success"]+events.get("failed",0))
    need(events["collection"] == events["assigned"] == 1)
    start, end = summary["checkpoints"]
    need(start["event"]=="collection" and start["pin"] == flow["pin"])
    need(end["event"]=="assigned" and end["advance"] is assigned)
    need(all(e["event"] in ("failed","subdivide") for e in summary["errors"]))
    need(len(summary["errors"])==events.get("subdivide",0)+events.get("failed",0))
    need(events["membership"]==len(flow["search"])+2*events.get("subdivide",0))
    need(all(e["returned"]-e["distinct"]==e["exact_repeats"]>0 for e in summary["repetitions"]))
    total = sum(item["count"] for item in flow["search"])
    need(total==sum(flow["population"]["records"].values()))
    need(all(0 <= max(row["bad_dates"],row["missing_flags"]) <= row["count"]
             for row in flow["search"]))
    if not assigned:
        need(end["flow"] == sha(pack(flow)))
    return total


def stop(data):
    need(sha(data)==STOP)
    item = json.loads(data)
    flow = item["flow"]
    need(population(flow,item["accounting"],False)==120642)
    need(flow["allocation"]["complete"]==25 and flow["allocation"]["tasks"]==[])


def check(flow, summary):
    need(flow["pin"]==seasons.pin())
    info = flow["allocation"]
    n = info["complete"]
    need(0<=n<=128)
    expected = ["title","access"] if n>=64 else ["title"] if n>=32 else []
    need(info["tasks"]==expected)
    need(info["groups_per_task"]==(n//len(expected) if expected else 0))
    need(info["unused"]==n-len(expected)*info["groups_per_task"])
    need(info["outlets"]==10*(n-info["unused"]))
    for size,row,count in zip((4,6), info["allocation_counts"], info["candidates"],strict=True):
        need(all(type(x) is int and x>=0 for x in row.values()))
        need(sum(row.values())==count)
        need(size*n<=row["selected"]<=size*(n+1))
    need([(x["year"],x["month"]) for x in flow["search"]]==
         [(y,m) for y in seasons.YEARS for m in (1,4,7,10)])
    total = population(flow,summary,bool(expected))
    annual = Counter()
    for item in flow["search"]:
        annual[str(item["year"])] += item["count"]
    need(summary["quarterly_totals"]==dict(annual))
    need(summary["events"]["count"]==len(seasons.YEARS))
    need(sum(summary["census"].values())==399807)
    return total


def account(folder):
    raw = (folder/"events.jsonl").read_bytes()
    flow = json.loads((folder/"flow.json").read_bytes())
    summary = collection.summarize(raw)
    census, quarters = {}, {}
    for item in map(json.loads,raw.splitlines()):
        if item["event"] == "count":
            census[str(item["year"])] = item["total"]
        if item["event"] == "membership" and item["stage"].startswith("season-"):
            key = item["stage"]
            need(key not in quarters)
            quarters[key] = item["distinct"]
    summary["census"] = census
    need(quarters=={"season-{year}-{month}".format(**row):row["count"] for row in flow["search"]})
    summary["quarterly_totals"] = {str(y):sum(quarters[f"season-{y}-{m}"] for m in (1,4,7,10))
                                   for y in seasons.YEARS}
    check(flow,summary)
    return pack(summary)


if __name__=="__main__":
    folder = Path(sys.argv[1]).resolve()
    stop((seasons.HERE/"stopped.json").read_bytes())
    summary = account(folder)
    with (folder/"collection.json").open("xb") as f:
        f.write(summary)
    print("Collection",sha(summary))
