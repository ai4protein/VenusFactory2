"""Paired development and test controls. A menu choice is one action across all contexts."""
from dataclasses import dataclass
from functools import lru_cache
from fractions import Fraction as Q
from math import fsum

from menu import AUDIT, DEN, SCALE, SHRUNK, need
from check_ridge import reference
from agent.scientist.evidence_lab.decision_updater import _ridge


def best(x):
    return x.index(max(x))


def features(x,i):
    a,s,w,d,m=[z/1000000 for z in x[i::2]]
    return 1,10*a,10*s,w,4*d,4*m,x[1-i]/100000,float(i)


@dataclass(frozen=True)
class Linear:
    beta: tuple

    def choose(self,x):
        def gain(i):
            return round(1e6*fsum(b*v for b,v in zip(self.beta,features(x,i),strict=True)))
        return best((0,gain(0),gain(1)))


@dataclass(frozen=True)
class Fixed:
    action:int

    def choose(self,x):
        return self.action


def controls(history):
    need(history and all(history))
    samples=[(features(c.features,i),(c.losses[0]-c.losses[i+1])/DEN,0.5/len(j))
             for j in history for c in j for i in (0,1)]
    beta=_ridge(samples)
    other=reference(samples)
    need(max(abs(x-y) for x,y in zip(beta,other,strict=True))<1e-9)
    means=[sum(sum(c.losses[k] for c in j) for j in history) for k in range(3)]
    return dict(keep=Fixed(0),install=Fixed(1),restore=Fixed(2),audit=AUDIT,
                shrunk=SHRUNK,ridge=Linear(tuple(beta)),constant=Fixed(means.index(min(means))))


def mixture(journal,prior):
    total=Q()
    for k,(p,y) in enumerate(journal):
        # One of the two starts is displaced except on ties, so build W,J,H explicitly.
        local=(sum(y[:4])+2*Q(prior[k],1000000))/6
        correction=(sum(y[:4])-Q(sum(p[:4]),1000000))/6
        for proba,truth in zip(p[16:],y[16:],strict=True):
            word=Q(proba,1000000)
            adjusted=min(1,max(0,word+correction))
            total+=((word+local+adjusted)/3-truth)**2
    return float(total/8)


def loss_vector(choices,cases):
    need(all(len(a)==len(b)>0 for a,b in zip(choices,cases,strict=True)))
    return [sum(c.losses[i] for c,i in zip(j,actions,strict=True))/(DEN*len(j))
            for j,actions in zip(cases,choices,strict=True)]


def decide(policy,inputs):
    choose=lru_cache(maxsize=None)(policy.choose)
    return tuple(tuple(choose(x) for x in j) for j in inputs)


def blind(cases):
    return tuple(tuple(c.features for c in j) for j in cases)


def summary(choices,cases):
    costs=loss_vector(choices,cases)
    pairs=[(c,i) for row,j in zip(choices,cases,strict=True) for i,c in zip(row,j,strict=True)]
    n=len(pairs)
    scale=SCALE/(DEN*n)
    need(n==len(cases)*len(cases[0]))
    counts=[sum(i==a for c,i in pairs) for a in range(3)]
    harmful=[sum(i==a and c.harm(i)>0 for c,i in pairs) for a in range(3)]
    paid=[round(scale*sum(c.harm(i) for c,i in pairs if i==a),8) for a in range(3)]
    gain=[round(scale*sum(c.losses[0]-c.losses[i] for c,i in pairs if i==a),8) for a in range(3)]
    return dict(loss=round(SCALE*fsum(costs)/len(costs),8),
                regret=round(scale*sum(c.losses[i]-min(c.losses) for c,i in pairs),8),
                selected=counts,harmful=harmful,cost=paid,contribution=gain,n=n,
                strict=[sum(i==a and c.best()==(i,) for c,i in pairs) for a in range(3)],
                opportunities=[sum(c.best()==(a,) for c,i in pairs) for a in range(3)])


def development(panel,waves):
    rows={}
    selected=[]
    allcases=[]
    for i,(test,_) in enumerate(waves):
        history=[j for g,w in enumerate(waves) if g!=i for j in w[0]]
        options=controls(history)
        selected.append(options["constant"].action)
        allcases.extend(test)
        for tag,rule in options.items():
            rows.setdefault(tag,[]).extend(decide(rule,blind(test)))
    result={k:summary(v,allcases) for k,v in rows.items()}
    fixed=[mixture(j,panel["prior"]) for w in panel["waves"] for j in w]
    need(len(fixed)==len(allcases))
    return dict(controls=result,mixture=round(SCALE*fsum(fixed)/len(fixed),8),constants=selected)
