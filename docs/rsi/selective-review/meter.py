"""Audit the public exposure sequence, deliveries and reported token counts."""
from collections import Counter
from datetime import datetime
import json
import math
import re

import sys

_saved = sys.path[:]
try:
    from writer import adapter, pin, reconstruct
finally:
    sys.path[:] = _saved
from rounds import ARMS, PANEL, Program, get, need, pack, sha


def usage(rows, events):
    need(len(rows) == len({r["case"] for r in rows}) == 36 and len(events) == 72)
    last_end = None
    order = [f"step-{w}-{i}-{ARMS[(i+t+w-1)%3]}"
             for w in range(1,5) for t in range(3) for i in range(3)]
    need([r["case"] for r in rows] == order)
    for start in range(0,36,3):
        before, after = [], []
        for j, r in enumerate(rows[start:start+3]):
            a = events[2*start+j]
            b = events[2*start+3+j]
            need(a["name"] == b["name"] == r["case"])
            need(a["event"] == "reserved" and b["event"] == r["status"])
            need(a["prompt_digest"] == r["request"] and b["digest"] == sha(adapter.wire(r)))
            need(all(re.fullmatch("[a-f0-9]{64}", r[k]) for k in ("request","receipt_digest")))
            before.append(datetime.fromisoformat(a["utc"]))
            after.append(datetime.fromisoformat(b["utc"]))
            need(r["status"] in ("valid","invalid_expression","failed_delivery"))
            need((r["status"] == "valid") == (r["rule"] is not None))
            if r["rule"] is not None:
                need(pack(Program(r["rule"]).export()) == pack(r["rule"]))
            need(type(r["seconds"]) in (int,float) and math.isfinite(r["seconds"]) and r["seconds"]>=0)
            need(type(r["reconnections"]) is int and r["reconnections"]>=0)
            need(all(type(r[x]) is bool for x in ("observed_model","observed_effort")))
            need(r["requested"] == "gpt-6.3-astra" and r["effort"] == "ultra")
            issues = r["issues"]
            need(type(issues) is list and all(type(k) is str and k for k in issues))
            need(issues == sorted(set(issues)) and not adapter.SERIOUS.intersection(issues))
            need(bool(issues) == (r["status"] == "failed_delivery"))
            cost = r["cost_usd"]
            need(cost is None or (type(cost) in (float,int) and math.isfinite(cost) and cost >= 0))
            u = r["usage"]
            need(set(u) == set(adapter.COUNTS))
            need(all(v is None or (type(v) is int and 0<=v<2**63) for v in u.values()))
            i,o,t,c,q = [u[k] for k in adapter.COUNTS]
            need(None in (i,o,t) or i+o == t)
            need(None in (i,c) or c<=i)
            need(None in (o,q) or q<=o)
        need(max(before) <= min(after) and (last_end is None or min(before) >= last_end))
        last_end = max(after)

    def count(group):
        cols = {k:[r["usage"][k] for r in group] for k in adapter.COUNTS}
        return dict(requests=len(group), valid=sum(r["status"]=="valid" for r in group),
                    status=dict(Counter(r["status"] for r in group)),
                    seconds=round(math.fsum(r["seconds"] for r in group),6),
                    reconnects=sum(r["reconnections"] for r in group),
                    model_confirmed=sum(r["observed_model"] for r in group),
                    effort_confirmed=sum(r["observed_effort"] for r in group),
                    missing_cost=sum(r["cost_usd"] is None for r in group),
                    tokens={k:sum(a) if None not in a else None for k,a in cols.items()},
                    known={k:sum(v for v in a if v is not None) for k,a in cols.items()},
                    missing={k:a.count(None) for k,a in cols.items()})
    return dict(all=count(rows), by_arm={arm:count([r for r in rows if r["case"].endswith(arm)])
                                        for arm in ARMS},
                by_wave=[count(rows[i:i+9]) for i in range(0,36,9)],
                invalid=count([r for r in rows if r["status"]!="valid"]))


def authenticate(folder, digest):
    refs = get(folder/"programs.lock", digest)
    need(refs["methods"] == pin() and refs["panel"] == PANEL)
    def log(key):
        raw = (folder/(key+".jsonl")).read_bytes()
        need(sha(raw)==refs[key])
        return [json.loads(x) for x in raw.splitlines()]
    rows, events, exposures = (log(k) for k in ("requests","attempts","exposures"))
    need(len(exposures) == 36 and all(type(event) is dict for event in exposures))
    counts = usage(rows, events)
    policies = get(folder/"programs.json", refs["programs"])
    need(pack(reconstruct(rows, exposures)) == pack(policies))
    return policies, counts
