"""Offline resource and eligibility audit. No model, network or file-system discovery."""
import json

from portable import need,digest,check_sampling,restore,ROOT
from authored import validate

COUNTERS=("input_tokens","output_tokens","total_tokens","cached_input_tokens","reasoning_output_tokens")


def pooled(rows):
    def sum_if_complete(terms):
        return None if None in terms else sum(terms)
    result=dict(calls=len(rows),valid=sum(r["status"]=="valid" for r in rows),
                failures=[r["case"] for r in rows if r["status"]!="valid"],
                seconds=round(sum(r["seconds"] for r in rows),6),
                model_reported=sum(r["observed_model"] for r in rows),
                effort_reported=sum(r["observed_effort"] for r in rows),
                reconnects=sum(r["reconnections"] for r in rows),
                cost_usd=sum_if_complete([r["cost_usd"] for r in rows]))
    for k in COUNTERS:
        result[k]=sum_if_complete([r["usage"][k] for r in rows])
    return result


def audit(data,bill):
    check_sampling([restore(b) for b in data["panels"]])
    rows=bill["requests"]
    need(bill["model"]=="gpt-6.3-astra" and bill["effort"]=="ultra")
    need(9<=len(rows)<=27 and len({r["case"] for r in rows})==len(rows))
    for row in rows:
        need(row["status"] in ("valid","invalid_expression","failed_delivery"))
        stats=row["usage"]
        need(set(stats)==set(COUNTERS))
        need(all(t is None or type(t) is int and t>=0 for t in stats.values()))
        a,b,c=(stats[k] for k in COUNTERS[:3])
        need(None in (a,b,c) or a+b<=c)
        need(stats["cached_input_tokens"] is None or a is None or stats["cached_input_tokens"]<=a)
        need(stats["reasoning_output_tokens"] is None or b is None or stats["reasoning_output_tokens"]<=b)
    proposals=data["locators"]
    need(len(proposals)==6)
    for i,(v,pair) in enumerate(zip(rows[:6],proposals,strict=True)):
        need(v["case"]=="author-"+str(i+1))
        need(len(pair)==2)
        if v["status"]=="valid":
            for x in pair:
                validate(x)
        else:
            need(pair==[None,None])
    methods=[]
    sets=[]
    for subset in (proposals[:3],proposals[3:]):
        ok=[p for p in subset if p!=[None,None]]
        need(len(ok)>=2)
        methods.append({tuple(x) for pair in ok for x in pair})
        sets.append({tuple(sorted(tuple(x) for x in pair)) for pair in ok})
    need(bill["matching"]==dict(training=len(methods[0]),test=len(methods[1]),
        shared=len(methods[0]&methods[1]),shared_pairs=len(sets[0]&sets[1]),
        identical_within_pair=sum(a==b for a,b in proposals)))
    for r,event in zip(rows[6:],data["revisions"],strict=True):
        need(r["case"]==event["case"] and r["status"]==event["status"])
    counts=dict(all=pooled(rows),authors=pooled(rows[:6]))
    for arm,suffix in (("shared","-g0"),("linked","-linked"),("rotated","-rotated")):
        counts[arm]=pooled([r for r in rows[6:] if r["case"].endswith(suffix)])
    need(counts==bill["totals"])
    need(counts["shared"]["calls"]==3)
    need(counts["linked"]["calls"]==counts["rotated"]["calls"]==3*counts["shared"]["valid"])
    return counts


if __name__=="__main__":
    raw=(ROOT/"resources.json").read_bytes()
    totals=audit(json.loads((ROOT/"study.json").read_bytes()),json.loads(raw))
    for k in ("authors","shared","linked","rotated","all"):
        v=totals[k]
        print(k,v["calls"],"calls",v["valid"],"valid",v["total_tokens"],"tokens",v["reconnects"],"reconnections")
    print(digest(raw))
