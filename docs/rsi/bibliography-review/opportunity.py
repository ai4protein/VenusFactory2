"""Hindsight bounds for the common mixture of offers, in hits per 100 slots."""
import math
from pathlib import Path
import sys

import checkpoints as cp
import diagnostic_trace as trace
from tally import need, wire, digest, protect


def spread(values):
    """The initial block is paid for but cannot use the offer."""
    _,b,c,d = values
    feasible = (0,b,b+c,b+c+d)
    return min(feasible)/4, max(feasible)/4


def limits(table,offers):
    n = len(table)
    width = len(table[0])
    need(n%16==0 and width and all(len(r)==width for r in table),"unbalanced test")
    values = []
    for p,wt in offers:
        k = trace.key(p["base"],p["pairs"])
        stages = [sum(q["tested"][k][0]-q["hit"] for q in b)*20/width for b in table[n//2:]]
        pairs = [spread(stages[j:j+4]) for j in range(0,len(stages),4)]
        values.append((wt,pairs))
    need(math.isclose(math.fsum(w for w,_ in values),1),"offer weight")
    return tuple([math.fsum(w*episodes[j][i] for w,episodes in values) for j in range(n//8)]
                 for i in (0,1))


def check(x,y):
    need(math.isclose(x,y,abs_tol=1e-10),"offer or scale mismatch")


def summarize(table,history,rows):
    frozen = cp.frozen_programs(history)
    bounds = {i:limits(table,cp.offers(frozen,i)) for i in cp.w.LINES}
    defaults = {}
    for row in rows:
        i = row["line"]
        lo,hi = bounds[i]
        for name,item in row["gate"].items():
            for b,h,val,cost in zip(lo,hi,item["payoff"],item["loss"],strict=True):
                check(h,val+cost)
                need(b-1e-10<=val<=h+1e-10,"feasibility")
        default = row["gate"]["default_fit"]["payoff"]
        for a,b in zip(default,defaults.setdefault(i,default),strict=True):
            check(a,b)
    lower,upper = [cp.average([cp.average(pair[k]) for pair in bounds.values()]) for k in (0,1)]
    result = []
    for kind in ("submitted","installed"):
        profile = cp.profile(rows,kind)
        for arm,score in profile.items():
            for early,late in (("1","3"),("3","5")):
                x,y = score[early],score[late]
                change = y["absolute"]-x["absolute"]
                movement = y["prior"]-x["prior"]
                gain = y["calibration"]-x["calibration"]
                check(change,y["over_default"]-x["over_default"])
                check(gain,change-movement)
                check(upper,y["absolute"]+y["loss"])
                result.append(dict(kind=kind,arm=arm,early=int(early),late=int(late),
                    floor=lower,ceiling=upper,over_start_bound=upper-score["1"]["absolute"],
                    default_bound=upper-y["default"],remaining=upper-y["absolute"],
                    fitted_change=change,prior_change=movement,calibration_change=gain))
    return result


def export(folder,destination):
    import audit_tables as audit
    import evidence
    _,diagnostic = evidence.inspect(folder)
    raw = (folder/"evidence.json").read_bytes()
    need(digest(raw)==evidence.RELEASE_INDEX,"released archive")
    files = evidence.data(folder/"evidence.json",digest(raw))["files"]
    def load(name):
        return evidence.data(folder/name,files[name])
    hist = [load(f"generation_{i}.json")["evaluation"]["decisions"] for i in range(1,6)]
    rows = []
    for key,report in diagnostic["conditions"].items():
        table = load(f"trace_{key}.json")
        replay = trace.compare(report,table,hist)
        rows.extend(dict(condition=key,**r) for r in summarize(table,hist,replay["rows"]))
    need(len(rows)==48,"coverage")
    pins = audit.write(destination,dict(opportunity=rows))
    protect(destination/"opportunity.json",wire(dict(evidence=digest(raw),tables=pins)))
    return rows


if __name__=="__main__":
    need(len(sys.argv)==3,"provide anonymous archive and destination")
    for r in export(*(Path(k) for k in sys.argv[1:])):
        if r["arm"]=="linked" and r["kind"]=="submitted":
            print(r["condition"],r["early"],r["late"],*(round(r[k],6) for k in
                  ("ceiling","over_start_bound","default_bound","fitted_change","prior_change")))
