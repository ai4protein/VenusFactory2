"""Reconstruct each real choice, fit the three candidates, and separate labels from features."""
from dataclasses import dataclass
from fractions import Fraction as Q
from itertools import product
import json
from math import isqrt
import sys

from survey import HERE, digest, need, pack, save
from panels import ACTIONS, ARMS, PARENTS, STARTS, Updater, checked_fit, make
from author import Stack

ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT/"src"))
from agent.scientist.evidence_lab.decision_updater import open_screen
from agent.scientist.evidence_lab.program_judge import Selector
sys.path.pop(0)
ARCHIVE=HERE.parent/"decision-updaters"/"programs.json"
PIN="4e5a5fdcb8d6abc994c30f2759100db5a712a201e29b451a300eb63773a47c96"
U=6000000
DEN=48*U**2
SCALE=10000
AUDIT=Selector(dict(install="a",restore="r"))
SHRUNK=Selector(dict(install=["sub","a","s"],restore=["sub","r","t"]))
COMBOS=tuple(product(range(2),range(2),PARENTS))


def menus(held=False):
    raw=ARCHIVE.read_bytes()
    need(digest(raw)==PIN)
    available=json.loads(raw)["lines"]
    need(sorted((r["line"],r["arm"]) for r in available)==sorted(product(range(3),ARMS)))
    collection=[]
    for row in available:
        stack=Stack()
        need(len(row["events"])==4 and row["active"][0]==stack.current.export())
        for i,event in enumerate(row["events"]):
            need(event["status"]=="valid")
            rule=event["rule"]
            if i:
                need(stack.previous is not None)
                versions=stack.current,Updater(rule["program"]),stack.previous
                need(len(set(versions))==3)
                if (row["line"]==2)==held:
                    collection.append(versions)
            stack=stack.revise(rule)
            need(row["active"][i+1]==stack.current.export())
    need(len(collection)==(9 if held else 18))
    return collection


def truncate(row,start):
    return [[p[:12]+p[start:start+4],y[:12]+y[start:start+4]] for p,y in row]


def policies(panel,versions):
    rows=[truncate(r,12) for r in panel["support"]]
    support=[make(r,r,panel["prior"],True) for r in rows]
    return {v:tuple(checked_fit(v,parent,[j[k][s] for j in support])
                    for k,s,parent in COMBOS) for v in versions}


def prepare(probabilities,observed,prior):
    """Accept only a 12-label prefix. The scored four outcomes have no argument."""
    return tuple(open_screen(probabilities[k],observed[k],prior[k],STARTS[s]) for k,s,_ in COMBOS)


def forecasts(screens,actors):
    def scaled(p):
        need(U%p.denominator==0)
        return p.numerator*(U//p.denominator)
    return tuple(scaled(x) for screen,agent in zip(screens,actors,strict=True)
                 for x in screen.predictions[ACTIONS.index(agent.choose(screen))])


def root(n,d):
    """Nearest integer to sqrt(n/d), handling exact half ties."""
    t=isqrt(n//d)
    residual=4*n-d*(2*t+1)**2
    return t+int(residual>0 or (residual==0 and t%2))


def article_sse(predictions,labels):
    result=[0]*4
    for i,z in enumerate(predictions):
        result[i%4]+=(z-U*labels[i//24][i%4])**2
    return result


def evidence(audit,future,labels):
    losses=[article_sse(v,labels) for v in audit]
    columns=[]
    for i in (1,2):
        diff=[x-y for x,y in zip(losses[0],losses[i],strict=True)]
        steps=[x-y for x,y in zip(future[i],future[0],strict=True)]
        # Sum((gain - mean)^2) divided by 4*(4-1) gives squared SEM.
        spread=4*sum(d*d for d in diff)-sum(diff)**2
        columns.append((round(Q(1000000*sum(diff),DEN)),
                        root(10**12*spread,48*(DEN//4)**2),
                        250000*sum(d>0 for d in diff),
                        root(10**12*sum(x*x for x in steps),DEN),
                        round(Q(1000000*sum(steps),48*U))))
    return tuple(x for pair in zip(*columns,strict=True) for x in pair)


@dataclass(frozen=True,slots=True)
class Case:
    features: tuple
    losses: tuple

    def harm(self,k):
        return self.losses[0]-min(self.losses) if k==0 else max(0,self.losses[k]-self.losses[0])

    def best(self):
        return tuple(k for k,v in enumerate(self.losses) if v==min(self.losses))


def labels(row,offset):
    return tuple(tuple(y[offset:offset+4]) for _,y in row)


def predictions(row,prior,models):
    inputs=[y[:12] for _,y in row]
    def stage(start):
        screens=prepare([p[:12]+p[start:start+4] for p,_ in row],inputs,prior)
        return {k:forecasts(screens,v) for k,v in models.items()}
    return stage(12),stage(16)


def close(row,donor,prior,models,sets,verify=True):
    audit,future=predictions(row,prior,models)
    previous=labels(row,12)
    real,wrong=labels(row,16),labels(donor,16)
    paired=[]
    rotated=[]
    for group in sets:
        a=tuple(audit[v] for v in group)
        f=tuple(future[v] for v in group)
        x=evidence(a,f,previous)
        for dest,answer in ((paired,real),(rotated,wrong)):
            y=tuple(sum(article_sse(v,answer)) for v in f)
            if verify:
                from check_choice import check
                check(a,f,previous,answer,x,y)
            dest.append(Case(x,y))
    return tuple(paired),tuple(rotated)


def generate(panel,groups,held=False):
    sets=menus(held)
    models=policies(panel,dict.fromkeys(v for group in sets for v in group))
    waves=[]
    for records in groups:
        journals=[close(row,records[(j-1)%len(records)] if not held else row,
                        panel["prior"],models,sets) for j,row in enumerate(records)]
        waves.append(tuple(zip(*journals,strict=True)))
    return waves


def encode(waves,held=False):
    # Features are shared, evaluation labels never rotated in the held sample.
    def pair(a,b):
        need(a.features==b.features)
        if held:
            need(a.losses==b.losses)
        return [a.features,a.losses]+([] if held else [b.losses])
    return [[ [pair(a,b) for a,b in zip(left,right,strict=True)]
              for left,right in zip(real,wrong,strict=True)] for real,wrong in waves]


def decode(data,held=False):
    def side(j,k):
        need(len(j)==(9 if held else 18))
        result=[]
        for record in j:
            need(len(record)==(2 if held else 3))
            x,y=record[0],record[1 if held else k]
            need(len(x)==10 and all(type(v) is int and abs(v)<=1000000 for v in x))
            need(len(y)==3 and all(type(v) is int and 0<=v<=DEN for v in y))
            result.append(Case(tuple(x),tuple(y)))
        return tuple(result)
    need(len(data)==4)
    return [tuple(tuple(side(j,k) for j in g) for k in (1,2)) for g in data]


def read_cases():
    return decode(json.loads((HERE/"offers.json").read_bytes()))


if __name__=="__main__":
    from project import load
    need(sys.argv[1:] in (["--write"],["--check"]))
    panel=load()
    waves=generate(panel,panel["waves"])
    output=encode(waves)
    path=HERE/"offers.json"
    if sys.argv[1]=="--write":
        save(path,output)
    need(pack(output)==path.read_bytes() and read_cases()==waves)
    print(digest(pack(output)))
