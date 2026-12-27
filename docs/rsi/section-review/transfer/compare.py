"""External comparison of previously frozen decision functions. Offline only."""
from collections import Counter, defaultdict
from pathlib import Path
from random import Random
import json
import sys

import acquire as sample
from acquire import HERE, LIB, PROTOCOL, need, sha, wire
from alternative import run as physical_replay
import selector as s
from scoring import summarize
from verify import NAMES, decode
from replay import validate

ENGINE="02ff16d86bf89388db506ac8baed1f6cb0dbfa258a38c4c46e248e5ca53e9c4d"
PERIODS=((1,),(2,),(3,),(2,3),(1,2,3))
PAIRS=(("g3_linked","g0"),("g3_linked","g3_rotated"),("g3_linked","g2_linked"))


def read_pin(stem,pin):
    need(type(pin) is str and len(pin)==64 and all(x in "0123456789abcdef" for x in pin))
    raw=(HERE/(stem+"-"+pin[:12]+".json")).read_bytes()
    need(sha(raw)==pin)
    return json.loads(raw)


def check_flags(flags):
    seen=set()
    for item in flags:
        need(set(item)=={"balanced","strict","component"})
        need(type(item["balanced"]) is bool and type(item["strict"]) is bool)
        k=item["component"]
        need(type(k) is int and 0<=k<=len(seen))
        seen.add(k)
    return Counter(v["component"] for v in flags)


def verified(pin):
    need(sha((HERE/"PROTOCOL.md").read_bytes())==PROTOCOL)
    need(sha(Path(sample.__file__).read_bytes())==ENGINE)
    obj=read_pin("external",pin)
    need(set(obj)=={"sampling","models","values","groups"})
    meta=read_pin("sampling",obj["sampling"])
    need(meta["protocol"]==PROTOCOL and meta["engine"]==ENGINE)
    ref=meta["reference"]
    need(ref["coverage"]==sample.COVERAGE and ref["summary"]==sample.WINDOWS)
    need((ref["journals"],ref["papers"])==(115,920))
    panels,flags=obj["values"],obj["groups"]
    flow=meta["flow"]
    n=flow["n"]
    need(n==len(flags)==len(panels)==flow["journals"]["chosen"] and n>0)
    need(flow["flags"]==sha(wire(flags)) and obj["models"]==[55,65,75,0])
    need(sum(meta["search"]["months"])==sum(flow["records"].values()))
    sizes=check_flags(flags)
    need((len(sizes),max(sizes.values()),sum(v==1 for v in sizes.values()))==
         (flow["components"],flow["largest"],flow["single"]))
    for k,label in (("strict","stricter"),("balanced","balanced")):
        need(sum(f[k] for f in flags)==flow[label])
    for group in panels:
        need(len(group)==4)
        for w in group:
            validate(w)
            for method in w["by_method"]:
                need(round(method[3],12)==method[3])
    return panels,flags


def frozen():
    source=(LIB/"revision"/"coefficients.json").read_bytes()
    need(sha(source)=="0aed4338bd630a52ec281e5d4abef264c8a157eb720ea12bdd433c921e0816cd")
    obj=json.loads(source)
    need(set(obj)==set(NAMES))
    rules={k:decode(obj[k]) for k in NAMES}
    rules.update(direct=s.parse("+01uoo"),proxy=s.parse("+01poo"))
    need(rules["g0"]==s.parse("+12coo +06loo +02uoo +01poo"))
    need(rules["g2_linked"]==s.parse("+12coo +06loo +02uoo -80pto +01too"))
    need(rules["g3_linked"]==s.parse("+12coo +06loo +02uoo +80pto +01too"))
    return rules


def trace(panels,rule,forced):
    # Identify the physical method independently of the names of the actions.
    counts,answers=physical_replay(panels,rule,forced)
    all_cases=[]
    values=[]
    indices=[]
    for idx,raw in enumerate(panels):
        group=[v["by_method"][1:3] for v in raw]
        hits=[0]*4
        choices=[[] for _ in range(4)]
        for origin in (1,0):
            for t,z,action,bucket in s.events(group,rule,origin,forced):
                pts=s.points(group[t][z])
                gap=pts-s.points(group[t][1-z])
                ask=answers[len(all_cases)]
                need(ask==(idx,1-2*origin,t,1-2*z,pts,action))
                all_cases.append((idx,origin,t,z,action,bucket,pts,gap))
                hits[t]+=pts
                choices[t].append(z)
        values.append(hits)
        indices.append(choices)
    need(len(all_cases)==len(answers)==len(panels)*(2 if forced else 6))
    table=summarize(all_cases)
    for k,by in table.items():
        for m,x in by.items():
            if m!="conditional_accuracy":
                need(counts[k,m]==x)
    return table,values,indices


def pool(rows,ts):
    return [sum(v[t] for t in ts) for v in rows]


def comparative(rows,clusters,draws=20000):
    # Inputs are orientation sums, not orientation averages.
    n=len(rows)
    need(n==len(clusters) and n>0 and draws>=100)
    blocks=defaultdict(list)
    for row,k in zip(rows,clusters,strict=True):
        blocks[k].append(row)
    parts=[(len(v),*(sum(y[t] for y in v) for t in (1,2,3))) for v in blocks.values()]
    boot=[[] for _ in PERIODS]
    rng=Random(88261)
    nc=len(parts)
    if nc>=2:
        for _ in range(draws):
            weight=x=y=z=0
            for _ in range(nc):
                w,a,b,c=parts[rng.randrange(nc)]
                weight+=w
                x+=a
                y+=b
                z+=c
            for col,delta in zip(boot,(x,y,z,y+z,x+y+z),strict=True):
                col.append(delta/weight)
    by={}
    for ts,sim in zip(PERIODS,boot,strict=True):
        journal=pool(rows,ts)
        scale=25/len(ts)
        interval=None
        if sim:
            sim.sort()
            interval=[scale*sim[(draws-1)//40], scale*sim[draws-1-draws//40]]
        by["".join(map(str,ts))]=dict(delta=sum(journal)/2,per100=sum(journal)*scale/n,
            wins=sum(v>0 for v in journal),losses=sum(v<0 for v in journal),
            ties=journal.count(0),ci=interval)
    return by


def mechanism(panels,choices,hits):
    counts=Counter()
    for i,group in enumerate(panels):
        for t in (1,2,3):
            a,b=group[t-1]["by_method"][1:3]
            same=s.points(a)==s.points(b)
            loss=round((a[3]-b[3])*1e12)
            need(loss==round(a[3]*1e12)-round(b[3]*1e12))
            kind="strict" if not same else "both_tied" if loss==0 else "loss_breaks_tie"
            left=choices["g2_linked"][i][t]
            right=choices["g3_linked"][i][t]
            diff=hits["g3_linked"][i][t]-hits["g2_linked"][i][t]
            if kind=="loss_breaks_tie":
                need(left==[int(loss<0)]*2 and right==[int(loss>0)]*2)
            if kind=="strict":
                need(left==right)
            counts[kind,"pairs"]+=1
            counts[kind,"switches"]+=sum(l!=r for l,r in zip(left,right,strict=True))
            counts[kind,"net"]+=diff
            counts[kind,("positive" if diff>0 else "negative" if diff<0 else "flat")]+=1
    return {k:{v:counts[k,v] for v in ("pairs","switches","positive","negative","flat","net")}
            for k in ("strict","both_tied","loss_breaks_tie")}


def analyze(panels,flags,draws=20000):
    if not panels:
        return None
    n=len(panels)
    labels=[r["component"] for r in flags]
    sizes=Counter(labels)
    need(len(labels)==n)
    tables={}
    scores={}
    choices={}
    for name,rule in frozen().items():
        table,values,actions=trace(panels,rule,False)
        forced=trace(panels,rule,True)[0]
        scores[name]=values
        choices[name]=actions
        tables[name]=dict(correct=sum(pool(values,(1,2,3)))/2,
            windows=[sum(col)/2 for col in list(zip(*values))[1:]],actions=table,forced=forced)
    fixed={str(m):sum(s.points(w["by_method"][i]) for j in panels for w in j[1:])
           for i,m in ((1,65),(2,75))}
    differences={}
    for lhs,rhs in PAIRS:
        diff=[[x-y for x,y in zip(a,b,strict=True)] for a,b in zip(scores[lhs],scores[rhs],strict=True)]
        differences[rhs]=comparative(diff,labels,draws)
    need(differences["g0"]["1"]["ties"]==n)
    breakdown=mechanism(panels,choices,scores)
    need(sum(v["net"] for v in breakdown.values())==2*differences["g2_linked"]["123"]["delta"])
    enough=len(sizes)>=30 and max(sizes.values())*5<=n
    passed=enough and all(differences[k]["123"]["ci"][0]>0 for k in ("g0","g3_rotated"))
    return dict(n=n,papers=n*6,components=len(sizes),largest=max(sizes.values()),adequate=enough,
                joint=passed,fixed=fixed,rules=tables,g3_minus=differences,mechanism=breakdown)


def main(pin):
    panels,flags=verified(pin)
    sizes=Counter(v["component"] for v in flags)
    result={}
    for kind in ("primary","strict","single","balanced"):
        keep=[i for i,f in enumerate(flags)
              if kind=="primary" or (sizes[f["component"]]==1 if kind=="single" else f[kind])]
        calc=analyze([panels[i] for i in keep],[flags[i] for i in keep])
        result[kind]=calc
        if calc is not None:
            print(kind,calc["n"],calc["components"],calc["largest"],calc["joint"],calc["fixed"])
            print({name:v["123"] for name,v in calc["g3_minus"].items()})
        else:
            print(kind,"empty")
    raw=wire(dict(protocol=PROTOCOL,source=pin,analysis=sha(Path(__file__).read_bytes()),results=result))
    key=sha(raw)
    path=HERE/("comparison-"+key[:12]+".json")
    if path.exists():
        need(path.read_bytes()==raw)
    else:
        with path.open("xb") as f:
            f.write(raw)
    p=result["primary"]
    print({k:v["windows"] for k,v in p["rules"].items()})
    print(p["mechanism"])
    print(key)


if __name__=="__main__":
    main(sys.argv[1])
