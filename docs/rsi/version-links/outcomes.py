"""Numerical replay and paired comparisons. All costs below are hindsight regret."""
from collections import Counter
from fractions import Fraction as Q
import json

import check_revision
import credit
import delivery
import revision as r
from reader import BASE, wire, require, save, digest


def check_public(report):
    """Check the published numerical projection without access to private transcripts."""
    manifest = r.registration()
    require(wire(manifest)==(BASE/"revision_lock.json").read_bytes().replace(b"\r\n",b"\n")
            and report["lock"]==digest(wire(manifest)), "revision sources")
    require(report["stopped"] is False, "incomplete study")
    check_revision.verify(report)
    slots = report["slots"]
    require(len(set(x["receipt"] for x in slots.values()))==39, "receipt reuse")
    for row in slots.values():
        counts = {k:row[k] for k in delivery.COUNTERS}
        require(counts==delivery._counts(counts),"counts")
        if row["program"] is not None:
            require(digest(wire(row["program"]))==row["formula_digest"],"rule hash")
    def batch(questions):
        return {k:slots[k] for k in questions}
    replay = r.run(r.data(),batch)
    require(wire(dict(replay,lock=report["lock"]))==wire(report),"numeric re-execution")


def original(rows, s):
    return [row for g in rows for row in g["groups"][s]]


def summary(rows):
    total = len(rows)
    known = [x for x in rows if x]
    counts = Counter(x["action"] for x in known)
    pay = sum((Q(x["gain"]) for x in known),Q())
    losses = [sum((Q(x["costs"][j]) for x in known),Q()) for j in range(4)]
    return dict(scheduled=total, missing=total-len(known), actions=dict(counts), mean=str(pay/total),
                regret=str(sum(losses)/total),cost_sums=list(map(str,losses)),
                positive_costs=[sum(Q(x["costs"][j])>0 for x in known) for j in range(4)],
                reassigned=sum(x["changed"] for x in known), across=sum(x["across"] for x in known),
                keep_recomputed=sum(x["forced"]!=x["learned_keep"] for x in known))


def paired(a,b):
    n = len(a)
    pairs = [(x,y) for x,y in zip(a,b,strict=True) if x and y]
    require(all(bool(x)==bool(y) for x,y in zip(a,b,strict=True)), "different support")
    gap = [Q(x["gain"])-Q(y["gain"]) for x,y in pairs]
    for (x,y),v in zip(pairs,gap,strict=True):
        require(v==sum(map(Q,y["costs"]))-sum(map(Q,x["costs"])), "nonconstant oracle")
    return dict(scheduled=n, delivered=len(pairs), diff=str(sum(gap,Q())/n),
                movement=str(sum(map(abs,gap),Q())/n), better=sum(x>0 for x in gap),
                worse=sum(x<0 for x in gap), changed=sum(x["action"]!=y["action"] for x,y in pairs),
                flipped_entry=sum((x["action"]=="R")!=(y["action"]=="R") for x,y in pairs),
                flipped_continuation=sum(x["forced"]!=y["forced"] for x,y in pairs),
                flipped_withdrawal=sum({x["action"],y["action"]}=={"W","A"} for x,y in pairs))


def reference(source, policy, start, end):
    prior = json.loads(credit.REFERENCE.read_bytes())["arms"][source][policy]["rows"]
    return [dict(gain=x["value"], action=x["action"], forced=x["forced"],
                 learned_keep=x["forced"],changed=False,across=False,
                 costs=[x["costs"][k] for k in ("missed","harmful","premature","retained")])
            if x["action"] else None for x in prior[4*start:4*end]]


def evaluate(report):
    check_public(report)
    slots, histories = report["slots"],report["paths"]
    means = {}
    costs = {}
    for branch in r.BRANCH:
        attributed = {h["slot"]:slots[h["slot"]] for p in r.SEQUENCES
                      for h in histories[r.name(p,branch)]}
        costs[branch] = r.accounting(attributed)
    for arm in credit.ARMS:
        panels = means[arm] = {}
        for label,lo,hi in (("g2",1,2),("g3",2,3),("g4",3,4),("g5",4,5),("later",2,5)):
            baselines = {k:reference(arm,k,lo,hi)
                         for k in ("fixed","joint","refuse","withdraw","accept")}
            panel = panels[label] = dict(controls={k:summary(x) for k,x in baselines.items()},runs={})
            for p in r.SEQUENCES:
                arms = {k:original(histories[r.name(p,k)][lo:hi],arm) for k in r.BRANCH}
                contrasts = {k:paired(arms["carry"],v)
                             for k,v in {**arms,**baselines}.items() if k!="carry"}
                if label=="g2":
                    require(all(not contrasts[k]["changed"] and not contrasts[k]["flipped_continuation"]
                                for k in r.BRANCH[1:]), "diverged before differential exposure")
                panel["runs"][str(p)] = dict(summaries={k:summary(x) for k,x in arms.items()},
                                              carry_minus=contrasts)
            panel["average"] = {k:str(sum(Q(x["carry_minus"][k]["diff"]) for x in
                                       panel["runs"].values())/3) for k in contrasts}
    formulas = [row["formula_digest"] for row in slots.values() if row["program"] is not None]
    return dict(replay=digest(wire(report)),sources=means,attributed=costs,
                valid=len(formulas),unique=len(set(formulas)),budget=report["budget"],
                within_360=sum(x["completed_by_360s"] for x in slots.values()),
                explicit_model=sum(x["actual_model"] is not None for x in slots.values()))


if __name__=="__main__":
    result = evaluate(json.loads((BASE/"revisions.json").read_bytes()))
    save(BASE/"revision_results.json",result)
    print(result["budget"])
    for src,values in result["sources"].items():
        print(src,{k:round(float(Q(v)),7) for k,v in values["later"]["average"].items()})
