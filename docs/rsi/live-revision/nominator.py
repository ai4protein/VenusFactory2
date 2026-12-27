"""Sequential candidate choice under full, shifted, selected or trial-only feedback."""
from fractions import Fraction as Q
import json

import gate
import diagnostics
from lag_transfer import avg
from loop import BASE
from reader import require, wire, digest, save

VARIANTS = ("linked","cold","selected","trials",*diagnostics.DROPS)
OFFSETS = range(1,9)


def choose(raw,variant,offset=0):
    """Return the whole path including the unscored warm-up."""
    require(variant in VARIANTS and offset in range(9) and (not offset or variant=="linked"),
            "unknown intervention")
    panel = [tuple(map(Q,b)) for b in raw]
    require(len(panel)==20 and all(len(w)==9 for w in panel),"panel dimensions")
    past = [[] for _ in range(9)]
    path = []
    for t in range(0,20,4):
        x,y = panel[t:t+2]
        scores = [((x[j]+y[j])/2+sum(prev))/(len(prev)+1) for j,prev in enumerate(past)]
        selected = max(range(9),key=scores.__getitem__)
        signals = tuple(zip(x,y,strict=True))
        tried = gate.Sealed((),"entry").choices(gate.FIXED,signals)
        b = panel[t+2]
        keep = gate.Sealed((),"keep").choices(gate.FIXED,signals,b)
        c = panel[t+3]
        tickets = tuple(gate.Outcome(sum(signals[i])>0,tried[i],keep[i],b[i],c[i]) for i in range(9))
        actual = tickets[selected]
        path.append(dict(choice=selected,used=len(past[selected]),action=actual.action,
                         forced=actual.continuation,target=str(actual.target),
                         gain=str(actual.gain),best=str(max(Q(),actual.b,actual.b+actual.c)/2),
                         errors=[k for k,f in diagnostics.DROPS.items() if f(actual)]))
        for j,h in enumerate(tickets):
            if variant=="cold" or (variant=="selected" and j!=selected):
                continue
            if variant=="trials" and (j!=selected or not h.tried):
                continue
            if variant in diagnostics.DROPS and diagnostics.DROPS[variant](h):
                continue
            past[(j+offset)%9].append(h.target)
    return path


def variants(data):
    return {**{name:[choose(p,name) for p in data] for name in VARIANTS},
            **{f"shift{i}":[choose(p,"linked",i) for p in data] for i in OFFSETS}}


def matrix(panels,field):
    return [[Q(row[field]) for row in p[1:]] for p in panels]


def statistics(cells):
    require(len(cells)==4 and all(len(row)==4 for row in cells),"four panels and four waves")
    def value(groups=range(4),waves=range(4)):
        return str(avg(cells[i][j] for i in groups for j in waves))
    omitted = [[i for i in range(4) if i!=k] for k in range(4)]
    return dict(mean=value(),first=value(waves=(0,1)),last=value(waves=(2,3)),
                panels=[value(groups=[i]) for i in range(4)],
                waves=[value(waves=[i]) for i in range(4)],
                omit_panel=[value(groups=s) for s in omitted],
                omit_wave=[value(waves=s) for s in omitted])


def compare(rows,base):
    diffs = [[a-b for a,b in zip(x,y,strict=True)] for x,y in zip(rows,base,strict=True)]
    stats = statistics(diffs)
    return dict(**stats,help=sum(x>0 for row in diffs for x in row),
                harm=sum(x<0 for row in diffs for x in row),
                positive=all(Q(x)>0 for x in [stats["mean"],*stats["omit_panel"],*stats["omit_wave"]]))


def run(data):
    paths = variants(data["offers"])
    gains = {k:matrix(v,"gain") for k,v in paths.items()}
    for p,trial in zip(paths["cold"],data["comparisons"]["enriched"]["cells"],strict=True):
        require(all(r["action"]==s["action"] and r["gain"]==s["gain"]
                    for r,s in zip(p[1:],trial,strict=True)),"cold reference")
    gains["eb"] = [[Q()]*4 for _ in range(4)]
    gains["shifts"] = [[avg(gains[f"shift{k}"][i][j] for k in OFFSETS) for j in range(4)]
                       for i in range(4)]
    stats = {k:statistics(v) for k,v in gains.items()}
    effects = {k:compare(gains["linked"],v) for k,v in gains.items() if k!="linked"}
    best = {k:statistics(matrix(v,"best")) for k,v in paths.items()}
    require(all(Q(stats[k]["mean"])<=Q(v["mean"])<=Q(data["comparisons"]["enriched"]["oracle"])
                for k,v in best.items()),"opportunity bounds")
    return dict(supply=digest(wire(data)),paths=paths,achieved=stats,available=best,effects=effects,
                stable=all(effects[k]["positive"] for k in ("eb","cold","shifts")))


if __name__=="__main__":
    out = run(json.loads((BASE/"supply.json").read_bytes()))
    save(BASE/"nominator.json",out)
    print("stable", out["stable"])
    for k in ("linked","cold","selected","trials","shifts",*diagnostics.DROPS):
        r = out["achieved"][k]
        print(k,*[round(float(Q(r[key])),4) for key in ("mean","first","last")])
