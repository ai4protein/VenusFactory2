"""Explore sensitivity to incorrect historical matching on fixed offers only."""
from math import fsum
from pathlib import Path
import sys

import audit_tables
import calibration_review as c
import episodes as e
import evidence
import learning as l
from release import data
import upper_review as u
import writing as w
from tally import digest, wire, need, protect


def _valid(row):
    return type(row) is tuple and len(row)==4 and all(type(x) is int for x in row)


def rotate(history, boundary, shift):
    need(type(history) is tuple and all(map(_valid,history)), "history")
    need(type(boundary) is int and 1<=boundary<=3 and type(shift) is int
         and 0<=shift<max(1,len(history)), "rotation")
    return tuple(row[:boundary]+later[boundary:] for row,later in
                 zip(history,history[shift:]+history[:shift],strict=True))


def probe(prior, history, offer, stage_slots, boundary):
    """Fit only on previous comparisons. Units of the answer are current hits."""
    need(_valid(offer) and type(stage_slots) is int and stage_slots>0 and e.PRICE%stage_slots==0,
         "current comparison")
    unit = e.PRICE//stage_slots
    need(all(abs(x)<=e.PRICE and x%unit==0 for x in offer), "current measurement")
    need(rotate(history,boundary,0)==history, "unaltered history")
    baseline = c._decision(prior,history,offer)
    n = max(0,len(history)-1)
    delta = [0]*6
    gain = 0
    altered = rematched = cuts = actions = payoffs = False
    for s in range(1,n+1):
        rotated = rotate(history,boundary,s)
        altered |= history!=rotated
        rematched |= sorted(history)!=sorted(rotated)
        alt = u._judge(u._refit(prior,rotated),offer)
        cuts |= alt["cuts"]!=baseline["cuts"]
        actions |= alt["action"]!=baseline["action"]
        payoffs |= alt["realized"]!=baseline["realized"]
        gain += baseline["realized"]-alt["realized"]
        for i in range(6):
            delta[i] += alt["costs"][i]-baseline["costs"][i]
    need(rematched or not (cuts or actions or payoffs), "unchanged multiset")
    need(gain==sum(delta) and all(x%unit==0 for x in delta), "loss accounting")
    size = max(1,n)*unit
    return dict(eligible=bool(n), altered=altered, rematched=rematched, cuts=cuts, actions=actions, payoffs=payoffs,
                realized=e.divide(baseline["realized"],unit), gain=gain/size,
                costs=[x/size for x in delta], offsets=n)


def run(records):
    """One decision per received offer in the actual sequence, three probes each."""
    reviewed = c.compare(records)
    output = []
    past = {}
    prior = {}
    cache = {}

    def measure(key, level, episode, rule, history, vote, budget):
        offer = tuple(vote["prefix"])
        for boundary in (1,2,3):
            item = (rule,history,offer,budget,boundary)
            if item not in cache:
                cache[item] = probe(*item)
            result = dict(cache[item])
            costs = dict(zip(e.LOSSES,result.pop("costs"),strict=True))
            need(result["realized"]*e.PRICE==vote["realized"]*budget, "current payoff")
            output.append(dict(**key, level=level, episode=episode, boundary=boundary,
                               stage_slots=budget, **result, **costs))

    for g,(record,panel) in enumerate(zip(records,reviewed,strict=True),1):
        if not record["blocks"]:
            continue
        slots = 5*record["blocks"][0]["questions"]
        for arm in w.ARMS:
            for i,case in enumerate(panel[arm]):
                row = record["decisions"][arm][i]
                key = dict(g=g,arm="shared" if g==1 else arm,line=i)
                if g==1 and arm!=w.ARMS[0]:
                    continue
                upper = case["upper"]["actual"]
                if upper:
                    series = arm,i
                    rule = prior.get(series,c.DEFAULT)
                    h = past.get(series,())
                    measure(key,"upper",1,rule,h,upper,slots*(len(record["blocks"])//4))
                    past[series] = h+(tuple(upper["prefix"]),)
                    if upper["action"]==3:
                        prior[series] = l.policy(row["program"])
                if case["lower"]:
                    h = ()
                    rule = l.policy(row["program"])
                    for episode,mode in enumerate(case["lower"],1):
                        vote = mode["actual"]
                        measure(key,"lower",episode,rule,h,vote,slots)
                        h += (tuple(vote["prefix"]),)
        if g==1:
            for a in w.ARMS[1:]:
                for i in w.LINES:
                    past[a,i] = past.get((w.ARMS[0],i),())
                    prior[a,i] = prior.get((w.ARMS[0],i),c.DEFAULT)
    return output


def summaries(rows):
    groups = {}
    for row in rows:
        key = row["g"],row["arm"],row["level"],row["boundary"]
        groups.setdefault(key,[]).append(row)
    for (g,arm,level,b),members in sorted(groups.items()):
        gain = fsum(r["gain"] for r in members)
        slots = sum(4*r["stage_slots"] for r in members)
        count = {k:sum(r[k] for r in members) for k in
                 ("eligible","altered","rematched","cuts","actions","payoffs")}
        pos = sum(r["gain"]>0 for r in members)
        neg = sum(r["gain"]<0 for r in members)
        yield dict(g=g,arm=arm,level=level,boundary=b,offered=len(members),slots=slots,
                   **count, positive=pos, negative=neg, neutral=len(members)-pos-neg,
                   gain=gain, per100=100*gain/slots,
                   **{k:fsum(r[k] for r in members) for k in e.LOSSES})


def export(folder,destination):
    index = (folder/"evidence.json").read_bytes()
    need(digest(index)==evidence.RELEASE_INDEX,"released archive")
    evidence.inspect(folder)
    manifest = data(folder/"evidence.json",digest(index))
    records = [data(folder/f,manifest["files"][f])["evaluation"] for f in
               (f"generation_{g}.json" for g in range(1,6))]
    rows = run(records)
    need(rows,"no delivered proposals")
    files = audit_tables.write(destination,dict(pairing=rows,pairing_summary=list(summaries(rows))))
    protect(destination/"pairing.json",wire(dict(evidence=digest(index),tables=files)))


if __name__=="__main__":
    need(len(sys.argv)==3, "provide the anonymous archive and an output directory")
    export(Path(sys.argv[1]),Path(sys.argv[2]))
