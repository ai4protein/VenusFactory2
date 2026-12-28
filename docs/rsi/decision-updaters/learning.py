"""Do fixed rules improve with more support? No authoring, tuning or promotion."""
from random import Random
from math import fsum
import sys

from assess import PRESENCE, SCALE
from panels import (HERE, START, RIDGE, Updater, evaluate, load, make, mean,
                    need, pack, paired, save, sha)
from screen import comparator

MISTAKES = Updater(dict(credit=["ifpos",["add","f",["add","i","u"]],["sub","g","p"],0],
                        score=START.export()["score"]))
METHODS = dict(presence=PRESENCE,ridge=RIDGE,start=START,harm=MISTAKES)
REPEATS = 10000


def bounds(differences,lengths,draws=REPEATS):
    """One draw of target journals reused across endpoints and methods."""
    need(all(n>0 for n in lengths) and all(len(x)==sum(lengths) for x in differences))
    rng = Random(231441)
    bins = [[] for _ in differences]
    n = sum(lengths)
    for _ in range(draws):
        sample = []
        pos = 0
        for size in lengths:
            sample.extend(pos+rng.randrange(size) for _ in range(size))
            pos += size
        for v,scores in zip(differences,bins,strict=True):
            scores.append(SCALE*fsum(v[i] for i in sample)/n)
    def summary(v,series):
        series.sort()
        return [round(x,6) for x in (
            SCALE*mean(v),series[(draws-1)*25//1000],series[(draws-1)*975//1000])]
    return [summary(v,s) for v,s in zip(differences,bins,strict=True)]


def lookup(rows):
    return [mean(r[i] for r in rows) for i in range(4)]


def winner(rows):
    averages = lookup(rows)
    return averages.index(min(averages))


def static(rows,prior,k,n):
    half = len(rows)//2
    source,targets = rows[:n],rows[half:]
    correct = [comparator(row,prior,k) for row in source]
    rotated = []
    for index,row in enumerate(source):
        obs = list(row)
        p,y = obs[k]
        obs[k] = [p,y[:12]+source[index-1][k][1][-4:]]
        rotated.append(comparator(obs,prior,k))
    a,b = winner(correct),winner(rotated)
    fixed = [comparator(r,prior,k) for r in targets]
    return a,b,[[*t,t[a],t[b]-t[a]] for t in fixed]


def measurements(warm,alt,endpoint):
    out = []
    for actual,perturbed,cold,base in zip(warm,*alt,strict=True):
        raw = []
        for e,x,y,p in zip(actual,perturbed,cold,base,strict=True):
            need(e[:3]==x[:3]==y[:3]==p[:3])
            if e[0]!=endpoint:
                continue
            raw.append([e[4],p[4]-e[4],x[4]-e[4],y[4]-e[4],*e[5:],
                        int(e[3]!=p[3]),int(e[3]!=x[3]),int(e[3]!=y[3])])
        need(len(raw)==6)
        out.append(list(map(mean,zip(*raw,strict=True))))
    return out


def totals(rows):
    names = ("loss","A","F","C","refusal","adoption","reversal","regret","vs_parent","vs_reassign","vs_empty")
    return {key:round(mean(column)*(SCALE if i<8 else 1),7)
            for i,(key,column) in enumerate(zip(names,zip(*rows,strict=True),strict=True))}


def study(panel):
    waves = paired(panel)
    lengths = [len(w[1][0]) for w in waves]
    if any(len(w[0][0])<2 for w in waves):
        return dict(status="insufficient")
    endpoints = [dict(curves={name:[] for name in METHODS},fixed=[],intervals={}) for _ in range(2)]
    sizes = []
    first = {}
    deltas = {}
    for step in range(1,5):
        examples = {(k,m):[] for k in range(2) for m in METHODS}
        static_rows = [[],[]]
        selections = [[],[]]
        size = []
        for wave,raw in zip(waves,panel["waves"],strict=True):
            (support,_),(target,_) = wave
            n = max(2,len(support)*step//4)
            size.append(n)
            matched = support[:n]
            shuffled = [make(raw[i],raw[(i-1)%n],panel["prior"],True) for i in range(n)]
            original = evaluate(START,[],target,mode="parent")
            for k in range(2):
                a,b,observed = static(raw,panel["prior"],k,n)
                selections[k].append([a,b])
                static_rows[k].extend(observed)
            for method,rule in METHODS.items():
                warm = evaluate(rule,matched,target,True)
                other = evaluate(rule,shuffled,target,True)
                cold = evaluate(rule,[],target,mode="cold")
                for k in range(2):
                    examples[k,method].extend(measurements(warm,(other,cold,original),k))
        sizes.append(size)
        for k,info in enumerate(endpoints):
            cols = [round(mean(c)*SCALE,7) for c in zip(*static_rows[k],strict=True)]
            info["fixed"].append(dict(values=cols,choices=selections[k]))
            for m in METHODS:
                rows = examples[k,m]
                need(len(rows)==sum(lengths))
                if m=="presence":
                    need(all(r[2]==0 and r[9]==0 for r in rows))
                info["curves"][m].append(totals(rows))
                if step==1:
                    first[k,m] = rows
                if step==4:
                    for c,key in ((1,"A"),(2,"F")):
                        deltas[k,m,key] = [a[c]-b[c] for a,b in zip(rows,first[k,m],strict=True)]
    limits = bounds(list(deltas.values()),lengths)
    for (k,m,key),values in zip(deltas,limits,strict=True):
        endpoints[k]["intervals"][m+"_"+key] = values
    return dict(status="observed",sizes=sizes,targets=lengths,results=endpoints)


if __name__=="__main__":
    need(len(sys.argv)==3 and sys.argv[1] in ("--write","--check"))
    result = study(load(sys.argv[2]))
    path = HERE/"learning.json"
    if sys.argv[1]=="--write":
        save(path,result)
    need(pack(result)==path.read_bytes())
    print(result["status"],sha(pack(result)))
