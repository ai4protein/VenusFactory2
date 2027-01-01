"""Recount every completed attempt and every distinct numerical revision."""
from collections import Counter
from datetime import datetime
from math import fsum
import sys

import editions as e
from editions import need
import evaluation_gate as gate
import schedule

HERE = e.HERE
TOKEN_FIELDS = ("input_tokens","cached_input_tokens","output_tokens","reasoning_output_tokens","total_tokens")
ARM = ("shared",*schedule.ORDER)


def resource(rows):
    """Unknown values stay unknown. Subsets are never added to input or output."""
    need(rows)
    spent = {}
    for k in TOKEN_FIELDS:
        seen = [r["usage"][k] for r in rows]
        need(all(x is None or (type(x) is int and x >= 0) for x in seen))
        n = seen.count(None)
        observed = [t for t in seen if t is not None]
        spent[k] = dict(total=None if n else sum(observed),missing=n,
                        measured=sum(observed) if observed else None)
    for r in rows:
        usage = r["usage"]
        total = usage["total_tokens"]
        if r["source"] == "summed":
            need(total == usage["input_tokens"] + usage["output_tokens"])
        for subset,whole in ((1,0),(3,2)):
            part,complete = (usage[TOKEN_FIELDS[j]] for j in (subset,whole))
            need(part is None or complete is None or part <= complete)
    n = len(rows)
    prices = [r["cost_usd"] for r in rows if r["cost_usd"] is not None]
    unique_rules = {e.pack(r["rule"]) for r in rows if r["rule"] is not None}
    return dict(n=n,status=dict(Counter(r["status"] for r in rows)),distinct_valid=len(unique_rules),
                requested=dict(Counter(r["requested"] for r in rows)),
                effort=dict(Counter(r["effort"] for r in rows)),cli=dict(Counter(r["version"] for r in rows)),
                confirmed_model=sum(r["confirmed_model"] for r in rows),
                confirmed_effort=sum(r["confirmed_effort"] for r in rows),
                sources=dict(Counter(r["source"] for r in rows)),
                missing_cost=n-len(prices),cost_usd=fsum(prices) if n==len(prices) else None,
                bytes=sum(r["input_bytes"] for r in rows),characters=sum(r["response_chars"] for r in rows),
                seconds=round(fsum(r["seconds"] for r in rows),6),
                reconnects=sum(r["reconnects"] for r in rows),
                tokens=spent)


def changes(previous):
    values,edits = {},{}
    for r in previous:
        name,program = r["case"],r["rule"]
        _,block,arm,g = name.split("-")
        seq = schedule.predecessors(int(block),arm,int(g))
        before = next((values[k] for k in reversed(seq) if values[k] is not None),schedule.verify.ZERO)
        values[name] = program
        modified = None if program is None else sorted(z for z in before if before[z] != program[z])
        edits[name] = modified
    return edits


def alterations(subset,events):
    items = [events[r["case"]] for r in subset]
    valid = [record for record in items if record is not None]
    return dict(same=valid.count([]),absent=items.count(None),total=len(items),
                functions={k:sum(k in v for v in valid) for k in sorted(schedule.verify.ZERO)},
                choice=sum(bool({"install","restore"}.intersection(v)) for v in valid),
                forecast=sum(bool({"rank","probe"}.intersection(v)) for v in valid))


def budget(rows):
    all_cases = {r["case"]:r for r in rows}
    need(len(rows) == len(all_cases) == 180)
    events = changes(rows)
    totals = resource(rows)
    batches,arms = {},{}
    for g in schedule.ROUNDS:
        for label in schedule.arms(g):
            cases = [all_cases[schedule.label(b,label,g)] for b in range(12)]
            batches[f"{label}.G{g}"] = dict(usage=resource(cases),edits=alterations(cases,events))
    for name in ARM:
        part = [r for r in rows if r["case"].split("-")[2] == name]
        arms[name] = resource(part)
    need(sum(v["n"] for v in arms.values()) == totals["n"])
    need(sum(v["tokens"]["total_tokens"]["total"] for v in arms.values()) ==
         totals["tokens"]["total_tokens"]["total"])
    paths = {}
    for arm in schedule.ORDER:
        keys = [name for j in range(12) for name in (
            *schedule.predecessors(j,arm,5),schedule.label(j,arm,5))]
        need(len(keys) == len(set(keys)) == 60)
        paths[arm] = resource([all_cases[k] for k in keys])
    return dict(unique=totals,groups=arms,batches=batches,paths=paths,edits=events)


def timing():
    elapsed = []
    for g in schedule.ROUNDS:
        packet,charges,_,_ = gate.plan.files(g)
        rows = e.document(charges)
        events = rows["events"]
        need(len(events) == 2*len(schedule.groups(g)))
        for j in range(0,len(events),2):
            left,right = [datetime.fromisoformat(v["utc"]) for v in events[j:j+2]]
            elapsed.append((left,right))
        spec = e.document(packet)
        need(spec["different"] == len({r["request"] for r in rows["responses"]}))
    need(len(elapsed)==60 and all(t <= u for (_,t),(u,_) in zip(elapsed,elapsed[1:])))
    return dict(trios=len(elapsed),first=elapsed[0][0].isoformat(),last=elapsed[-1][1].isoformat(),
                active_seconds=round(fsum((b-a).total_seconds() for a,b in elapsed),6),
                elapsed_seconds=(elapsed[-1][1]-elapsed[0][0]).total_seconds())


def output(token):
    rows = gate.accepted(token)
    result = budget(rows)
    for g in schedule.ROUNDS:
        stored = e.document(gate.plan.files(g)[1])["charges"]["arm"]
        for name,reading in stored.items():
            now = result["batches"][f"{name}.G{g}"]["usage"]
            need(reading["n"] == now["n"] == 12)
            need(reading["response_status"] == now["status"])
            for key in TOKEN_FIELDS:
                counter = now["tokens"][key]
                need(reading["totals"][key] == counter["total"])
                need(reading["missing"][key] == counter["missing"])
                need(reading["measured"][key] == counter["measured"])
    return dict(final=token,design=gate.DESIGN,accounting=e.sha(e.read(HERE/"resource_use.py")),
                time=timing(),**result)


if __name__ == "__main__":
    need(__debug__ and len(sys.argv) == 3 and sys.argv[1] in ("--record","--check"))
    sys.addaudithook(e.offline)
    final = schedule.digest(sys.argv[2])
    print("usage",gate.plan.save(HERE/"usage.json",output(final),sys.argv[1]=="--record"))
