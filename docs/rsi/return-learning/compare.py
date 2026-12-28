"""Observed offers are bounded expressions. Recompute every score twice."""
from collections import defaultdict
from functools import lru_cache
import json
from random import Random
import sys

from frame import HERE, need, cost
from independent import independent

sys.path.insert(0,str(HERE.parents[2]/"src"))
from agent.scientist.evidence_lab.return_policy import Program, freeze


ARMS = ("paired","permuted","unaided")
FIXED = ("recent","own","shrink")
DEFAULT = Program(dict(offer="c",restore="d"))
SCALE = 43200


def rows(data,n):
    need(type(data) is list and len(data)==n)
    result = []
    for r in data:
        need(type(r) is list and len(r)==4 and all(type(v) is int and 0<=v<=3 for v in r))
        result.append(tuple(r))
    return tuple(result)


def tick(q,scale=120):
    a = q*scale
    need(a.denominator==1)
    return int(a)


def cases(program, support, targets, mode="recent"):
    need(mode in FIXED)
    prepared = freeze(program,support,fixed=mode)
    records = []
    for x,y,t,z in targets:
        offer = prepared.begin(x,y)
        vote = offer.screen(t)
        p = tick(vote.prediction)
        records.append(dict(r=tick(offer.r),c=tick(offer.c),q=tick(offer.q),
                            b=tick(vote.b),d=tick(vote.d,SCALE),score=vote.score,
                            restore=vote.restore,prediction=p,loss=cost(p,z)))
    check = independent(program.to_data(),support,targets,mode)
    for row,other in zip(records,check,strict=True):
        need(all(other[k]==v for k,v in row.items()))
    return check


def shuffle(data, seed):
    # Shuffle the complete fourth count. No original outcomes enter the report.
    indices = defaultdict(list)
    for i,v in enumerate(data):
        indices[v[0]].append(i)
    rng = Random(seed)
    changed = list(data)
    for key in sorted(indices):
        recipient = indices[key]
        donors = list(recipient)
        rng.shuffle(donors)
        for i,j in zip(recipient,donors,strict=True):
            changed[i] = (*data[i][:3], data[j][3])
    return tuple(changed)


def train_set(data, generation, line, arm):
    need(arm in ARMS and generation in range(1,5) and line in range(3))
    return shuffle(data,260520+10*generation+line) if arm=="permuted" else data


def batches(data):
    need(len(data) in (12,24,36))
    return [(data[j:j+6], data[j+6:j+12]) for j in range(0,len(data),12)]


def preview(program, data):
    summary = []
    for memory,targets in batches(data):
        shown = []
        for target,a,b in zip(targets,cases(program,memory,targets),
                              cases(program,memory,targets,"own"),strict=True):
            def report(action):
                g = cost(action["b"],target[3])-cost(action["r"],target[3])
                return [action["b"],int(action["restore"]),g]
            shown.append([list(target), report(a), report(b)])
        summary.append([list(map(list,memory)),shown])
    return json.dumps(summary,separators=(",",":"))


@lru_cache(maxsize=1024)
def review(program, data):
    return sum(r["loss"] for h,t in batches(data) for mode in ("recent","own")
               for r in cases(program,h,t,mode))


def elect(previous, offer, data):
    # Keep a failed delivery even when the predecessor looks better.
    need(len(data)==24 and previous)
    incumbent = previous[-1]
    options = [("hold",incumbent)]
    if len(previous)>1:
        options.append(("return",previous[-2]))
    if offer is not None:
        options.append(("adopt",offer))
    totals = {k:review(p,data) for k,p in options}
    chosen = min(totals,key=totals.get) if offer is not None else "failed"
    active = previous
    if chosen=="return":
        active = previous[:-1]
    if chosen=="adopt":
        active = previous+(offer,)
    return active,dict(choice=chosen,submitted=None if offer is None else offer.to_data(),
                       totals=totals,active=active[-1].to_data(),depth=len(active))
