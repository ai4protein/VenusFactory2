"""Apply a reusable revision to a reference learning rule. No model access."""
from dataclasses import dataclass
from fractions import Fraction as Q
import sys

import refit as f
from refit import mean, require
import requests_numeric as rx
from requests_numeric import correction, digest, wire
sys.path.insert(0,str(rx.LIVE))
import gate
import second_gate

MODELS = ("adjusted","title")
START = dict(update="step",entry="u",keep="u")
CHECKS = ("full","self","next","previous","empty")


@dataclass(frozen=True)
class Task:
    parent: tuple
    signals: tuple
    targets: tuple


def features(bank,keys,parent,shift):
    def fit(stat, strength):
        child = f.solve(stat,Q(1,strength),parent)
        return tuple(Q(a-b,f.MICRO) for a,b in zip(child,parent,strict=True))

    groups = []
    for i,k in enumerate(keys):
        donor = None if shift is None else bank[keys[(i+shift)%3]]
        groups.append(f.moments(f.matched(bank[k], donor)))
    stat = tuple(map(mean,zip(*groups,strict=True)))
    step,light,strong = (fit(stat,n) for n in (100,1000,10))
    singles = [fit(x,100) for x in groups]
    values = []
    for j in range(3):
        column = [x[j] for x in singles]
        lo, hi = min(column), max(column)
        values.append((Q(j),Q(parent[j],f.MICRO),step[j],light[j],strong[j],
                       lo,hi,mean(column),hi-lo))
    return tuple(values)


def build(indices,condition="full"):
    require(condition in CHECKS,"condition")
    base,schedule = f.allocate()
    data = f.load()
    idx = tuple(indices)
    require(len(idx)==len(set(idx)) and all(type(i) is int and 0<=i<50 for i in idx),
            "group positions")
    bank = {}
    shift = dict(self=0,next=1,previous=2).get(condition)
    for model in MODELS:
        records = f.journals(data,model)
        parent = f.solve(f.aggregate(records,base),Q(1,1000),f.ZERO)
        tasks = []
        for i in idx:
            source,targets = schedule[i]
            inputs = features(records,source,parent,shift)
            if condition=="empty":
                inputs = tuple(row[:2]+(Q(),)*7 for row in inputs)
            tasks.append(Task(parent,inputs,tuple(records[k] for k in targets)))
        bank[model] = tuple(tasks)
    return bank


def revision(tree, task):
    code = correction._compile(rx.translated(tree))
    out = []
    for start,row in zip(task.parent,task.signals,strict=True):
        env = dict(zip(correction.FIELDS,row,strict=True))
        change = correction._compute(code,env)
        out.append(min(f.MICRO,max(-f.MICRO,start+round(change*f.MICRO))))
    return tuple(out)


def periods(weight,journal):
    # Unedited minus current loss. The first two entries sum to A.
    v = [0]*6
    for block in journal:
        delta = f.refit(weight,block.inputs)
        for i,obs in enumerate(block.tests):
            v[i] += f.value(delta,obs)
    scale = 200000*len(journal)
    return tuple(Q(a,scale) for a in (v[0],v[1],v[2]+v[3],v[4]+v[5]))


def observe(tree,task):
    # Bind the vector before refitting on any of the target journals.
    w = revision(tree, task)
    baseline = tuple(periods(task.parent,j) for j in task.targets)
    new = tuple(periods(w,j) for j in task.targets)
    return w,baseline,tuple(tuple(x-y for x,y in zip(a,b,strict=True))
                            for a,b in zip(new,baseline,strict=True))


def permits(program):
    return {name:program[name] for name in ("entry","keep")}


def decide(program,previous,offers):
    pair = permits(program)
    votes = gate.batch(pair,previous,offers)
    prefix = tuple((z.early,z.tried,z.continuation,z.b,z.c) for z in previous)
    for z,offer in zip(votes,offers,strict=True):
        require((z.tried,z.continuation)==second_gate.decide(pair,prefix,*offer[:3]),
                "vote disagreement")
    return votes


def shift(offers):
    order = sorted(range(3), key=lambda i:(sum(offers[i][:2]),i))
    idx = dict(zip(order,reversed(order),strict=True))
    return tuple(row[:2]+offers[idx[i]][2:] for i,row in enumerate(offers))


def report(history):
    result = []
    for positive in (False,True):
        for action in "RWA":
            rows = [h for h in history if h.early==positive and h.action==action]
            values = [sum((z.b for z in rows),Q()),sum((z.c for z in rows),Q())]
            values += [sum((z.costs()[k] for z in rows),Q()) for k in range(4)]
            result.append([int(positive),action,len(rows),*[round(float(v),7) for v in values]])
    return result


def play(program,bank,altered=False):
    traces, details = {}, {}
    for model in MODELS:
        prior, steps = (), []
        for task in bank[model]:
            w,baseline,actual = observe(program["update"],task)
            offers = shift(actual) if altered else actual
            batch = decide(program,prior,offers)
            prior += batch
            steps.append(dict(weights=list(w), offers=[list(map(str,x)) for x in offers],
                              votes=[gate.pack(h) for h in batch],
                              gain=str(mean(h.gain for h in batch)),
                              baseline=str(mean((t[2]+t[3])/2 for t in baseline)),
                              audit=str(mean(h.c for h in batch)),
                              start_audit=str(mean(t[3] for t in baseline))))
        traces[model] = steps
        details[model] = report(prior)
    return dict(steps=traces, report=details)


def combined(trace):
    return tuple(mean(Q(item["gain"]) for item in pair)
                 for pair in zip(*(trace["steps"][m] for m in MODELS),strict=True))


def comparison(before,after):
    changes = [b-a for a,b in zip(combined(before),combined(after),strict=True)]
    require(len(changes)==8,"eight groups")
    return tuple(mean(changes[i:i+2])/(2 if i<4 else 1) for i in range(0,8,2))
