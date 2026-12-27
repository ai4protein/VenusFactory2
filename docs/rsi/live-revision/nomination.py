"""Post hoc supervision on fixed nominations in two entirely observed pools."""
from fractions import Fraction as Q
import json

import diagnostics
import gate
import loop
import lag_transfer
from reader import digest, require, save, wire
from supply import POOLS
from lag_transfer import avg

MEMORY = ("full","cold","executed")


def select(panel, size):
    matrix = [list(map(Q,w[:size])) for w in panel]
    require(len(matrix)==20 and all(len(w)==size for w in matrix),"pool shape")
    rows = []
    for i in range(0,20,4):
        x,y = matrix[i:i+2]
        j = max(range(size),key=lambda k:x[k]+y[k])
        rows.append(tuple(matrix[a][j] for a in range(i,i+4)))
    return tuple(rows)


def judge(program,rows,mode):
    history = ()
    for offer in rows:
        result = diagnostics.limited(program,history,(offer,),mode)
        history += result
    return history[1:]


def flatten(items):
    return tuple(t for p in items for t in p)


def compare(sets, ceiling, nominated):
    rows = flatten(sets)
    value = avg(z.gain for z in rows)
    require(value<=nominated<=ceiling,"loss ordering")
    gaps = dict(value=str(value),nomination_gap=str(ceiling-nominated),
                action_gap=str(nominated-value))
    return dict(**gaps,**gate.account(rows),
                panel=[str(avg(z.gain for z in items)) for items in sets])


def study(source,report):
    programs,paths = lag_transfer.inventory(report)
    results = {}
    for group,size in POOLS.items():
        rows = [select(p,size) for p in source["offers"]]
        base = source["comparisons"][group]
        ceiling = Q(base["oracle"])
        nominated = avg(max(Q(),b,b+c)/2 for r in rows for _,_,b,c in r[1:])
        def score(program,mode="full"):
            return [judge(program,p,mode) for p in rows]
        controls = {label:compare(score(rule),ceiling,nominated)
                    for label,rule in lag_transfer.RULES.items()}
        require(controls["fixed"]["value"]==base["gain"],"selector score")
        for p,ref in zip(score(gate.FIXED),base["cells"],strict=True):
            require(all(v.action==r["action"] and str(v.gain)==r["gain"]
                        for v,r in zip(p,ref,strict=True)),"selector action")
        scores = {}
        for key,rule in programs.items():
            samples = {k:score(rule,k) for k in MEMORY}
            scores[key] = {k:compare(v,ceiling,nominated) for k,v in samples.items()}
            scores[key]["switches"] = {
                k:diagnostics.transitions(flatten(samples["full"]),flatten(samples[k])) for k in MEMORY[1:]}
        means = {}
        for arm in loop.ARMS:
            means[arm] = []
            for g in range(6):
                times = [scores[paths[f"{s}-{arm}"][g]] for s in loop.SEQS]
                means[arm].append({m:str(avg(Q(r[m]["value"]) for r in times)) for m in MEMORY})
        results[group] = dict(controls=controls,ceiling=str(ceiling),nomination=str(nominated),
                              rules=scores,by_arm=means)
    return dict(supply=digest(wire(source)),pilot=digest(wire(report)),paths=paths,groups=results)


if __name__=="__main__":
    output = study(*(json.loads((loop.BASE/(k+".json")).read_bytes()) for k in ("supply","pilot")))
    save(loop.BASE/"nomination.json",output)
    for group,r in output["groups"].items():
        print(group, "pool",float(Q(r["ceiling"])),"nomination",float(Q(r["nomination"])),
              "fixed",float(Q(r["controls"]["fixed"]["value"])),
              "linked",[round(float(Q(s["full"])),5) for s in r["by_arm"]["linked"]])
