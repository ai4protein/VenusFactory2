"""Reconstruct programs, feedback, review histories and costs from numeric records."""
from collections import Counter
import re

import decisions
import episodes as e
import learning as l
import metering
import writing as w
from tally import wire, digest, need


def sha(x):
    return type(x) is str and len(x)==64 and set(x)<=set("0123456789abcdef")


def validate_slot(row,message):
    fields = set(w.receipts.PUBLIC)|{"observed_effort","usage_events","program","receipt"}
    if row["program"] is not None:
        fields.add("formula_digest")
    need(set(row)==fields and sha(row["receipt"]) and
         row["prompt_sha256"]==digest(message.encode()),"slot binding")
    need(row["error"] is None or row["error"] in w.receipts.PROBLEMS|{"invalid_program"},"error type")
    need(not w.STOP.intersection(row["problems"]),"stopping error")
    need(row["version"] is None or (type(row["version"]) is str and
         re.fullmatch(r"codex-cli [0-9]+(?:\.[0-9]+){2}(?:-(?:alpha|beta|rc)(?:\.[0-9]+){1,3})?",
                      row["version"])), "public version")
    check = dict(row,model_unavailable=False)
    if check["answer_sha256"] is None:
        del check["answer_sha256"]
    if row["error"]=="invalid_program":
        check["error"] = None
    w.receipts._validate(check)
    metering.verify(row)
    if row["error"] is None:
        need(row["formula_digest"]==l.fingerprint(row["program"]),"program binding")
    else:
        need(row["program"] is None,"program after failure")
    if check["error"] is None:
        need(sha(row["answer_sha256"]),"missing response commitment")


def deliveries(calls,history):
    g = len(history)+1
    plan = w.waves(g)
    expected = dict(plan=w.PLAN,generation=g,template=w.TEXT,requested=w.delivery.MODEL,
                    effort=w.delivery.EFFORT,timeout=w.receipts.TIMEOUT,characters=w.delivery.LIMIT,
                    order=[w.slot(g,a,i) for group in plan for a,i in group])
    need(digest(w.PROMPT.read_bytes())==w.TEXT and digest(w.BASE.read_bytes())==w.PLAN,"writer files")
    template = w.PROMPT.read_bytes().decode("ascii")
    slots = calls["slots"]
    need(set(expected["order"])==set(slots),"missing requests")
    expected.update(slots=slots,usage=w.usage(list(slots.values())))
    need(wire(expected)==wire(calls),"call metadata")
    prior_end = None
    for group in plan:
        finish = []
        for arm,line in group:
            row = slots[w.slot(g,arm,line)]
            message = w.prompt(template,arm,line,history)
            validate_slot(row,message)
            start = w.receipts._stamp(row["started"])
            need(prior_end is None or start>=prior_end,"interleaved waves")
            finish.append(w.receipts._stamp(row["finished"]))
        prior_end = max(finish)
    return w.submissions(calls)


def metrics(r):
    fields = set("questions available hidden reachable empty_hidden uniform raw ties normalized".split())
    need(set(r)==fields,"summary keys")
    q = r["questions"]
    need(type(q) is int and 0<=q<=10000,"question total")
    for k in ("available","hidden","reachable","empty_hidden"):
        need(type(r[k]) is int and 0<=r[k]<=10**8,"tally")
    need(0<=r["reachable"]<=r["hidden"] and r["available"]<=5*q and r["empty_hidden"]<=q,
         "coverage")
    for k,n in (("raw",15),("ties",15),("normalized",12)):
        bound = q if k=="ties" else min(r["available"],r["reachable"])
        need(type(r[k]) is list and len(r[k])==n and all(type(i) is int and 0<=i<=bound for i in r[k]),
             "comparator vector")
    need(type(r["uniform"]) in (int,float) and 0<=r["uniform"]<=min(r["available"],r["reachable"])+1e-6,
         "uniform comparison")


def bindings(fitted,record):
    need(set(fitted)=={"fit","reference","slopes"} and type(fitted["slopes"]) is list and
         len(fitted["slopes"])==3,"calibration parameters")
    for row in fitted["slopes"]:
        l.vector(row,12,-10**9,10**9)
    for r in fitted["fit"]+record["blocks"]:
        metrics(r)
    winner = max(range(15),key=lambda i:sum(z["raw"][i] for z in fitted["fit"]))
    need(type(fitted["reference"]) is int and winner==fitted["reference"],"comparator")
    blocks = record["blocks"]
    if not blocks:
        need(record["paths"]=={},"unassigned paths")
        return
    width = blocks[0]["questions"]
    need(1<=width<=10 and all(r["questions"]==width for r in blocks),"uniform width")
    for path in record["paths"].values():
        need(len(path)*4==len(blocks),"episode coverage")
        for i,row in enumerate(path):
            group = blocks[4*i:4*i+4]
            base = [r["raw"][winner] for r in group]
            need(row["base"]==base,"baseline count")
            solo = [(sum(r["normalized"][j] for r in group)-sum(base))*604800//width
                    for j in range(12)]
            need(row["solo"]==solo,"reported history")
            for j,b in enumerate(group):
                need(0<=row["own"][j]<=min(b["available"],b["reachable"]),"candidate bounds")


def feedback_audit(rows):
    result = {}
    for a,group in rows.items():
        result[a] = dict(available=sum(r["report"] is not None for r in group))
        if a=="reassigned":
            normal = [wire(r["report"]) for r in group]
            offset = normal[1:]+normal[:1]
            need(Counter(offset)==Counter(normal),"report marginal")
            result[a].update(equal=sum(x==y for x,y in zip(normal,offset,strict=True)))
    return result


def replay(series):
    need(1<=len(series)<=5,"chronology")
    state = e.new_states(w.ARMS)
    history,records,tracking = [],[],[]
    seen = set()
    old = None
    for g,pair in enumerate(series,1):
        need(set(pair)=={"calls","evaluation"},"stage fields")
        calls,record = pair["calls"],pair["evaluation"]
        submitted = deliveries(calls,history)
        group = list(calls["slots"].values())
        start = min(w.receipts._stamp(s["started"]) for s in group)
        need(old is None or start>=old,"generation timing")
        old = max(w.receipts._stamp(s["finished"]) for s in group)
        seen.update(s["receipt"] for s in group)
        need(len(seen)==6+24*(g-1),"receipt reuse")
        if g==1:
            fitted = record["fitted"]
        bindings(fitted,record)
        state,decisions_seen,paths = e.step(state,submitted,g,paths=record["paths"])
        expected = dict(generation=g,panel=str(2010+2*g),fitted=fitted,blocks=record["blocks"],
                        paths=paths,decisions=decisions_seen)
        need(wire(record)==wire(expected),"reconstructed stage")
        tracking.append(dict(feedback=feedback_audit(decisions_seen),
                             distinct_inputs=len({r["prompt_sha256"] for r in group}),
                             distinct_outputs=len({r["formula_digest"] for r in group if r["program"]}),
                             failures=sum(r["error"] is not None for r in group)))
        history.append(decisions_seen)
        records.append(record)
    all_slots = [r for item in series for r in item["calls"]["slots"].values()]
    return dict(generations=decisions.development(records),aggregate=decisions.aggregate(records),
                requests=len(all_slots),usage=w.usage(all_slots),checks=tracking,
                model_unknown=sum(r["actual_model"] is None for r in all_slots),
                effort_unknown=sum(r["observed_effort"] is None for r in all_slots))


def verified(vault,g):
    import trajectory as tr
    tr.accepted(vault,g)
    tr.advance(vault,g)
    examples = []
    for i in range(1,g+1):
        record = tr.data(tr.snapshot(vault,i),None)
        recount = tr.data(vault/f"recount-{i}.json",None)
        n = sum(b["questions"] for b in record["blocks"])
        expected = dict(record=digest(wire(record)),questions=n,rankings=n*(27+len(record["paths"])),
                        episodes=sum(map(len,record["paths"].values())))
        if i==1:
            count = sum(b["questions"] for b in record["fitted"]["fit"])
            expected["calibration"] = dict(questions=count,rankings=count*27,episodes=0)
        need(wire(recount)==wire(expected),"recount binding")
        calls = tr.data(vault/f"calls-{i}.json",None)
        examples.append(dict(calls=calls,evaluation=record))
    return examples,replay(examples)
