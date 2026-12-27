"""Bounded arithmetic data only. No dynamic code, lookups, or identifiers."""
import json

import numpy as np

from features import FIELDS, MAX
from tally import need, wire, digest
from agent.scientist.evidence_lab.sequential_review import Policy

SIZE = len(FIELDS)
UNIT = 30240
NAMES = {"w","mean","last","spread","balance","miss","harm","back","late","n"}
ARITY = {"abs":1,"neg":1,"add":2,"sub":2,"mul":2,"max":2,"min":2,"pos":3}
START = dict(base=[100]+[0]*11,pairs=[],update=0,review=[[1],[1,1],[1,1,1]],
             cuts=[0,0,0],penalty=[1,1,1])


def bounded(x,low=-100,high=100):
    need(type(x) is int and low<=x<=high,"integer range")
    return x


def vector(x,n,low=-100,high=100):
    need(type(x) is list and len(x)==n,"vector size")
    return tuple(bounded(z,low,high) for z in x)


def unique(pairs):
    need(len(dict(pairs))==len(pairs),"duplicate key")
    return dict(pairs)


def check(node,level=1):
    need(level<=8,"update depth")
    if type(node) is int:
        bounded(node)
    elif type(node) is str:
        need(node in NAMES,"unknown variable")
    else:
        need(type(node) is list and node and type(node[0]) is str and
             ARITY.get(node[0])==len(node)-1,"update operation")
        return 1+sum(check(x,level+1) for x in node[1:])
    return 1


def policy(tree):
    rows = tree["review"]
    need(type(rows) is list and len(rows)==3,"weights")
    rows = tuple(vector(v,i,-10,10) for i,v in enumerate(rows,1))
    cuts = vector(tree["cuts"],3,-20,20)
    penalty = vector(tree["penalty"],3,0,100)
    return Policy(rows,tuple(UNIT*v*sum(map(abs,w)) for v,w in zip(cuts,rows,strict=True)),penalty)


def validate(tree):
    need(type(tree) is dict and set(tree)==set(START),"program shape")
    vector(tree["base"],SIZE)
    pairs = tree["pairs"]
    need(type(pairs) is list and len(pairs)<=12,"terms")
    for term in pairs:
        i,j,_ = vector(term,3)
        need(0<=i<SIZE and 0<=j<SIZE,"term index")
    need(check(tree["update"])<=63,"update size")
    policy(tree)
    return tree


def parse(text):
    need(type(text) is str and 0<len(text)<=8000, "program length")
    try:
        return validate(json.loads(text,object_pairs_hook=unique))
    except RecursionError:
        raise ValueError("excessive nesting") from None


def fingerprint(tree):
    return digest(wire(validate(tree)))


def clip(x):
    return min(100,max(-100,x))


def trunc(a,b):
    need(b>0,"division")
    return abs(a)//b if a>=0 else -(abs(a)//b)


def compute(node,env):
    if type(node) is int:
        return node
    if type(node) is str:
        return env[node]
    op,*parts = node
    x = [compute(k,env) for k in parts]
    if op=="abs":
        return abs(x[0])
    if op=="neg":
        return -x[0]
    if op=="pos":
        return x[1] if x[0]>0 else x[2]
    a,b = x
    if op=="mul":
        return trunc(a*b,100)
    if op=="max":
        return max(a,b)
    if op=="min":
        return min(a,b)
    if op=="add":
        return clip(a+b)
    need(op=="sub","op")
    return clip(a-b)


def weights(tree,history):
    """Each history entry is (twelve summed block gains, completed offer)."""
    if not history:
        return tuple(tree["base"])
    n = len(history)
    costs = [tuple(r.losses.values()) for _,r in history]
    # Cost per allocated slot, in tenths of a hit per 100 slots.
    totals = [sum(row[j] for row in costs) for j in range(6)]

    def price(k):
        return clip(trunc(10*k,4*n*UNIT))

    common = dict(n=clip(n),miss=price(totals[0]+totals[2]),harm=price(totals[1]+totals[3]),
                  back=price(totals[4]),late=price(totals[5]))
    result = []
    for i,w in enumerate(tree["base"]):
        vals = [int(entry[i]) for entry,_ in history]
        env = dict(w=w, mean=price(sum(vals)),
                   last=clip(trunc(10*vals[-1],4*UNIT)),
                   spread=clip(trunc(10*(max(vals)-min(vals)),4*UNIT)),
                   balance=trunc(100*sum((x>0)-(x<0) for x in vals),n),**common)
        result.append(clip(w+compute(tree["update"],env)))
    return tuple(result)


def scores(x, main, pairs):
    need(x.ndim==2 and x.shape[1]==SIZE and x.dtype==np.int16,"inputs")
    w = np.array(vector(list(main),SIZE),dtype=np.int64)
    out = x @ w
    for i,j,c in pairs:
        out += c*((x[:,i].astype(np.int64)*x[:,j])//MAX)
    need(out.dtype==np.int64,"score precision")
    return out
