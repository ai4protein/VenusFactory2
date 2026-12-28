"""Check reservations, strict delivery order and all known usage."""
from collections import Counter
from datetime import datetime
import re

from writer import adapter,need,sha
from adapter import wire as pack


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
