"""Run the source and target interventions without a model or network."""
from collections import Counter
from fractions import Fraction as Q
import json
import sys

import refit as f
from refit import mean, require

sys.path.insert(0,str(f.HERE.parent/"venue-editor"))
import scalar_editor as original

SCHEMES = ("main","light","strong","unchanged","local","pooled","uncorrected",
           "source_self","source_next","source_previous",
           "target_self","target_next","target_previous")
SHIFTS = ("self","next","previous")


def write(data):
    return (json.dumps(data, allow_nan=False, sort_keys=True, separators=(",",":"))+"\n").encode()


def vote(a,b,c):
    action = "R" if a<=0 else "W" if a+b<=0 else "A"
    paid = {"R":Q(), "W":b/2, "A":(b+c)/2}[action]
    best = max(Q(),b,b+c)/2
    require(best>=paid, "bound")
    return dict(action=action,a=str(a),b=str(b),c=str(c),gain=str(paid),best=str(best))


def assess(parent,w,pairs):
    base, new = (f.score(x,pairs) for x in (parent,w))
    decision = vote(*(a-b for a,b in zip(new,base,strict=True)))
    return dict(parent=list(map(str,base)),proposed=list(map(str,new)),**decision)


def group(bank,source,targets,parent):
    require(len(set(source+targets))==6, "journal reuse")
    stat = f.aggregate(bank,source)
    proposals = {name:f.solve(stat,Q(1,n),parent)
                 for name,n in zip(SCHEMES[:3],(100,1000,10),strict=True)}
    proposals.update(unchanged=parent,local=f.LOCAL,pooled=f.POOLED,uncorrected=f.ZERO)
    for i,shift in enumerate(SHIFTS):
        proposals["source_"+shift] = f.solve(f.aggregate(bank,source,i),Q(1,100),parent)
        proposals["target_"+shift] = proposals["main"]
    require(set(proposals)==set(SCHEMES), "arms")
    arms = {}
    for key in SCHEMES:
        w = proposals[key]
        shift = SHIFTS.index(key[7:]) if key.startswith("target_") else None
        outcomes = []
        for i,k in enumerate(targets):
            donor = None if shift is None else bank[targets[(i+shift)%3]]
            pairs = f.matched(bank[k],donor)
            outcomes.append(assess(parent,w,pairs))
        arms[key] = dict(weights=list(w), decisions=outcomes)
    first = [list(f.refit(proposals["main"],bank[k][0].inputs)) for k in targets]
    return dict(source=list(source),targets=list(targets),first=first,arms=arms)


def differences(groups, one, two, key):
    return [mean(Q(a[key])-Q(b[key]) for a,b in zip(g["arms"][one]["decisions"],
                     g["arms"][two]["decisions"], strict=True)) for g in groups]


def contrasts(groups):
    pairs = [("main","unchanged"), ("main","local"), ("main","pooled"),
             ("main","uncorrected"), ("main","light"), ("main","strong")]
    for prefix in ("source_", "target_"):
        pairs.append(("main",prefix+"self"))
        pairs += [(prefix+"self",prefix+k) for k in SHIFTS[1:]]
    out = []
    for one,two in pairs:
        row = dict(first=one,second=two)
        for k in ("gain","c"):
            diffs = differences(groups,one,two,k)
            lo = [(sum(diffs)-z)/(len(diffs)-1) for z in diffs]
            row[k] = dict(mean=str(mean(diffs)), positive=sum(z>0 for z in diffs),
                          negative=sum(z<0 for z in diffs),without=[str(min(lo)),str(max(lo))])
        out.append(row)
    return out


def report(groups):
    require(len(groups)==50, "incomplete")
    estimates = {}
    for key in SCHEMES:
        rows = [r for g in groups for r in g["arms"][key]["decisions"]]
        require(len(rows)==150, "target count")
        est = {k:str(mean(Q(r[k]) for r in rows)) for k in ("a","b","c","gain","best")}
        est.update(actions=dict(Counter(r["action"] for r in rows)),
                   changed=sum(g["arms"][key]["weights"]!=g["arms"]["unchanged"]["weights"]
                               for g in groups))
        estimates[key] = est
    actions = [g["arms"]["main"]["decisions"] for g in groups]
    signs = {act+symbol:sum(any(r["action"]==act and direction*Q(r["c"])>0 for r in rows)
                           for rows in actions) for act in "RWA"
             for symbol,direction in (("+",1),("-",-1))}
    stages = []
    for i in range(0,len(groups),10):
        stages.append({k+symbol:sum(any(direction*Q(r[k])>0 for r in rows)
                                    for rows in actions[i:i+10])
                       for k in ("b","c") for symbol,direction in (("+",1),("-",-1))})
    different = sum(any(x!=g["first"][0] for x in g["first"][1:]) for g in groups)
    enough = (min(signs.values())>=3 and all(min(r.values())>0 for r in stages)
              and different>=40)
    return dict(signs=signs,stages=stages,different=different,support=enough,
                estimates=estimates,contrasts=contrasts(groups))


def check_previous(data,bank,predictor):
    rules = dict(edit=["div","d",4], trial="a", keep=["add","a","b"])
    blocks = [x for journal in bank for x in journal]
    differences = []
    for index,(cell,row) in enumerate(zip(blocks,data["statistics"][predictor],strict=True)):
        edits, gains, action, paid = original.evaluate(rules,row)
        new = f.refit(f.LOCAL,cell.inputs)
        require(gains==[f.value(edits,period) for period in cell.tests], "old formula")
        if edits!=list(new):
            differences.append(dict(block=index,old=edits,new=list(new)))
    return differences


def run():
    data = f.load()
    base, schedule = f.allocate()
    models = {}
    for predictor in ("adjusted","title"):
        bank = f.journals(data,predictor)
        parent = f.solve(f.aggregate(bank,base),Q(1,1000),f.ZERO)
        old = check_previous(data,bank,predictor)
        groups = [group(bank,source,targets,parent) for source,targets in schedule]
        results = report(groups)
        models[predictor] = dict(parent=list(parent), differences=old,
                                 groups=groups, summary=results)
    return dict(development=f.HASH,protocol=f.digest(f.read(f.HERE/"PROTOCOL.md")),
                reference=list(base),models=models,
                support=all(m["summary"]["support"] for m in models.values()))


if __name__=="__main__":
    out = run()
    path = f.HERE/"refits.json"
    if path.exists():
        require(f.read(path)==write(out), "changed results")
    else:
        with path.open("xb") as file:
            file.write(write(out))
    for name, item in out["models"].items():
        s = item["summary"]
        print(name, item["parent"], "old differences",len(item["differences"]))
        print("support",s["support"],s["different"],s["signs"],s["stages"])
        for arm,r in s["estimates"].items():
            print(arm,*[round(float(Q(r[k])),5) for k in ("c","gain","best")],r["actions"])
