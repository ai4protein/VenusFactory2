"""Trace both sides of a feedback contrast to paired changes in action."""
from itertools import product
import json
from math import isfinite, fsum
import sys

from assess import SCALE
from learning import METHODS
from panels import (ACTIONS, ARMS, HERE, PARENTS, Updater, evaluate, load, make, mean,
                    need, pack, paired, save, sha)


def shifts(before,after,k):
    need(k in (0,1) and len(before)==len(after)>0)
    routes = {a+"_"+b:[] for a,b in product(ACTIONS,repeat=2)}
    changed = better = worse = 0
    required = set(product(range(2),PARENTS))
    for old,new in zip(before,after,strict=True):
        seen = set()
        for a,b in zip(old,new,strict=True):
            need(a[:3]==b[:3])
            if a[0]!=k:
                continue
            need(a[1:3] not in seen and a[1:3] in required)
            seen.add(a[1:3])
            need(a[3] in ACTIONS and b[3] in ACTIONS)
            need(all(isfinite(n) and 0<=n<=1 for n in (a[4],b[4])))
            gain = a[4]-b[4]
            need(a[3]!=b[3] or gain==0)
            changed += a[3]!=b[3]
            better += gain>0
            worse += gain<0
            routes[a[3]+"_"+b[3]].append(gain)
        need(seen==required)
    n = len(before)*len(required)
    def scale(x):
        return round(SCALE*fsum(x)/n,9)
    total = scale(v for values in routes.values() for v in values)
    parts = {key:[len(data),scale(data)] for key,data in routes.items()}
    need(abs(total-fsum(p[1] for p in parts.values()))<1e-7)
    return dict(gain=total,pairs=n,changed=changed,better=better,worse=worse,
                tied_changes=changed-better-worse,routes=parts)


def compare(before,after):
    result = []
    for k in range(2):
        t = shifts(before[0],after[0],k)
        r = shifts(before[1],after[1],k)
        result.append(dict(linked=t,rotated=r,A=t["gain"],F=round(t["gain"]-r["gain"],9)))
    return result


def fixed(panel,waves,learning):
    if learning["status"]=="insufficient":
        need(any(len(w[0][0])<2 for w in waves))
        return {}
    out = {}
    for name,rule in METHODS.items():
        early,late = ([],[]),([],[])
        for raw,((full,other),(targets,_)) in zip(panel["waves"],waves,strict=True):
            n = max(2,len(full)//4)
            rotated = [make(raw[j],raw[(j-1)%n],panel["prior"],True) for j in range(n)]
            for scores,history in ((early,(full[:n],rotated)),(late,(full,other))):
                for dest,rows in zip(scores,history,strict=True):
                    dest.extend(evaluate(rule,rows,targets,True))
        out[name] = compare(early,late)
        for stats,results in zip(out[name],learning["results"],strict=True):
            curve = results["curves"][name]
            for metric in ("A","F"):
                need(abs(stats[metric]-(curve[-1][metric]-curve[0][metric]))<1e-6)
    return out


def authored(wave,programs,qualification):
    (support,rotated),(targets,_) = wave
    result = []
    for line in programs["lines"]:
        def apply(g):
            rule = Updater(line["active"][g])
            return [evaluate(rule,h,targets,True) for h in (support,rotated)]
        result.append(dict(arm=line["arm"],line=line["line"],effects=compare(apply(1),apply(3))))
    for arm in ARMS:
        rows = [e for line in result if line["arm"]==arm for e in line["effects"]]
        need(len(rows)==6)
        for metric in ("A","F"):
            need(abs(mean(r[metric] for r in rows)-qualification["gain"][metric][arm])<1e-6)
    return result


if __name__=="__main__":
    need(len(sys.argv)==3 and sys.argv[1] in ("--write","--check"))
    def read(name):
        return json.loads((HERE/name).read_bytes())
    panel = load(sys.argv[2])
    waves = paired(panel)
    report = dict(fixed=fixed(panel,waves,read("learning.json")),authored=[])
    if read("support.json")["advance"]:
        report["authored"] = authored(waves[3],read("programs.json"),read("assessment.json")["qualification"])
    dest = HERE/"changes.json"
    if sys.argv[1]=="--write":
        save(dest,report)
    need(pack(report)==dest.read_bytes())
    print(sha(pack(report)))
