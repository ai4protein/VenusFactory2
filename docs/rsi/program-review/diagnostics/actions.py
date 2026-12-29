"""Compare the same frozen program judge with and without one switch."""
from itertools import product
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT))
from menu import ARMS, DEN, SCALE, Selector, close, digest, menus, need, pack, policies, save
from project import load


def improvement(gains,n):
    # One integer total per journal. Divide by the full number of choices.
    unit=DEN*n
    total=sum(gains)
    m=len(gains)
    need(m>=2 and n%m==0)
    return dict(gain=total*SCALE/unit,positive=sum(x>0 for x in gains),
                negative=sum(x<0 for x in gains),unchanged=gains.count(0),
                omit=[(total-x)*SCALE/((n-n//m)*DEN) for x in (max(gains),min(gains))])


def resolve(programs,actions,cases):
    """Yield one journal at a time with all its menus and writing lines."""
    need(len(programs)==len(actions)==3)
    for j,group in enumerate(cases):
        data=[]
        for rule,line in zip(programs,actions,strict=True):
            for case,recorded in zip(group,line[j],strict=True):
                need(rule.choose(case.features)==recorded)
                data.append((case,recorded,rule))
        yield data


def ablate(blocks,disable):
    need(disable in (1,2))
    name=("install","restore")[disable-1]
    totals=[]
    programs={}
    n=selected=positive=negative=tied=strict=missed=beneficial=harm=0
    for rows in blocks:
        diff=0
        for case,action,rule in rows:
            if rule not in programs:
                programs[rule]=Selector(rule.export()|{name:-1})
            alternate=programs[rule].choose(case.features)
            need(alternate!=disable)
            effects=case.losses
            n+=1
            delta=effects[alternate]-effects[action]
            diff+=delta
            unique=case.best()==(disable,)
            strict+=unique
            if action==disable:
                selected+=1
                positive+=delta>0
                negative+=delta<0
                tied+=delta==0
                beneficial+=effects[0]>effects[action]
                harm+=effects[0]<effects[action]
            else:
                need(alternate==action)
                missed+=unique
        totals.append(diff)
    need(positive+negative+tied==selected and strict-missed<=positive)
    return dict(improvement(totals,n),n=n,used=selected,better=positive,worse=negative,equal=tied,
                best=strict,missed=missed,beat_keep=beneficial,lost_keep=harm)


def parts(case,action):
    v=case.losses
    cost=v[action]-min(v)
    components=[0,0,0]
    components[action]=cost if action==0 else max(0,v[action]-v[0])
    return (*components,cost-sum(components))


def change(before,after):
    routes={(a,b):[0,0] for a,b in product(range(3),repeat=2)}
    old,new=[0]*4,[0]*4
    n=better=worse=ties=0
    totals=[]
    for left,right in zip(before,after,strict=True):
        delta=0
        for (case,a,_),(other,b,_) in zip(left,right,strict=True):
            need(case==other)
            n+=1
            gain=case.losses[a]-case.losses[b]
            delta+=gain
            routes[a,b][0]+=1
            routes[a,b][1]+=gain
            better+=gain>0
            worse+=gain<0
            ties+=a!=b and gain==0
            for i,(x,y) in enumerate(zip(parts(case,a),parts(case,b),strict=True)):
                old[i]+=x
                new[i]+=y
        totals.append(delta)
    need(sum(x[1] for x in routes.values())==sum(totals)==sum(old)-sum(new))
    need(better+worse+ties==sum(v[0] for (a,b),v in routes.items() if a!=b))
    return dict(improvement(totals,n),n=n,better=better,worse=worse,tied_changes=ties,
                parts=[(a-b)*SCALE/(DEN*n) for a,b in zip(old,new,strict=True)],
                routes={str(a)+str(b):[count,gain*SCALE/(DEN*n)] for (a,b),(count,gain) in routes.items()})


def compare(judges,recorded,cases,summary):
    data={}
    for arm in ARMS:
        versions=sorted((v for v in judges["lines"] if v["arm"]==arm),key=lambda v:v["line"])
        paths=recorded["arms"][arm]
        need([p["line"] for p in versions]==[0,1,2])
        groups=[]
        results=[]
        for g in range(5):
            programs=[Selector(row["active"][g]) for row in versions]
            current=list(resolve(programs,[line[g] for line in paths],cases))
            groups.append(current)
            results.append({name:ablate(current,k) for k,name in enumerate(("install","restore"),1)})
            for k,name in enumerate(("install","restore"),1):
                original=summary[arm][g]
                effect=results[-1][name]
                need(effect["used"]==original["selected"][k] and effect["best"]==original["opportunities"][k])
                need(effect["lost_keep"]==original["harmful"][k] and effect["n"]==original["n"])
        steps={}
        for a,b in [(0,1),(1,2),(2,3),(3,4),(1,4)]:
            entry=change(groups[a],groups[b])
            need(abs(entry["gain"]-(summary[arm][a]["loss"]-summary[arm][b]["loss"]))<1e-6)
            steps[f"{a}_{b}"]=entry
        data[arm]=dict(actions=results,changes=steps)
    return data


def measure():
    def read(path):
        return json.loads((ROOT/path).read_bytes())
    # Read only already released observations and decisions, never the private projection.
    result=read("result.json")
    record=read("decisions.json")
    versions=read("judges.json")
    panel=load()
    held=read("evaluation.json")
    info=read("flow.json")
    need(digest(pack(held))==info["held"] and list(map(len,held))==info["sizes"][4:])
    sets=menus(True)
    models=policies(panel,dict.fromkeys(v for group in sets for v in group))
    cases=[close(row,row,panel["prior"],models,sets)[0] for wave in held for row in wave]
    need(len(cases)==sum(info["sizes"][4:]))
    types=[0]*4
    variable=0
    for group in cases:
        variable+=any(len(set(c.losses))>1 for c in group)
        for c in group:
            types[len(set(c.losses))]+=1
    return dict(journals=len(cases),variable=variable,distinct=types,
                arms=compare(versions,record,cases,result["summary"]))


if __name__=="__main__":
    need(sys.argv[1:] in (["--write"],["--check"]))
    data=measure()
    path=HERE/"actions.json"
    if sys.argv[1:]==["--write"]:
        save(path,data)
    need(path.read_bytes()==pack(data))
    print(digest(pack(data)))
