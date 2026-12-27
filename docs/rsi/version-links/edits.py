"""A bounded, data-only language for editing a normalized title ranker."""
import json
import math

CASE = ("margin", "miss", "spread", "agreement", "n")
EDIT = ("w", "avg", "mag", "bad", "good", "err", "n")
OPS = dict(add=2,sub=2,mul=2,div=2,min=2,max=2,abs=1,ifpos=3)
START = '{"case":1,"edit":["mul",0.1,"avg"]}'


def unique(pairs):
    value = dict(pairs)
    if len(pairs)!=len(value):
        raise ValueError("duplicate key")
    return value


def validate(node, fields, depth=1):
    if depth>8:
        raise ValueError("depth")
    if type(node) is str and node in fields:
        return 1
    if type(node) in (int,float) and -8<=node<=8:
        return 1
    if (type(node) is not list or not node or type(node[0]) is not str
            or OPS.get(node[0])!=len(node)-1):
        raise ValueError("expression")
    size = 1+sum(validate(child,fields,depth+1) for child in node[1:])
    if size>48:
        raise ValueError("nodes")
    return size


def parse(program):
    if type(program) is not str or not 0<len(program)<=8000:
        raise ValueError("program length")
    try:
        data = json.loads(program,object_pairs_hook=unique)
    except RecursionError as error:
        raise ValueError("nested input") from error
    if type(data) is not dict or set(data)!={"case","edit"}:
        raise ValueError("program schema")
    validate(data["case"],CASE)
    validate(data["edit"],EDIT)
    return data


def compute(tree, env):
    if type(tree) is str:
        return env[tree]
    if type(tree) is not list:
        return tree
    op = tree[0]
    x = compute(tree[1], env)
    if op=="ifpos":
        return compute(tree[2] if x>0 else tree[3], env)
    if op=="abs":
        return abs(x)
    y = compute(tree[2],env)
    if op=="add":
        value = x+y
    elif op=="sub":
        value = x-y
    elif op=="mul":
        value = x*y
    elif op=="div":
        value = x/y if abs(y)>=1e-6 else 0.
    elif op=="max":
        value = max(x,y)
    elif op=="min":
        value = min(x,y)
    else:
        raise ValueError("operator")
    return max(-32.,min(32.,value))


def _bounded(v):
    return type(v) in (float,int) and 0<=v<=1


def update(program, weights, samples):
    """Each sample is (linked features, best rival features, incorrect top vote)."""
    expr = parse(program)
    if (type(weights) is not tuple or len(weights)!=11 or not all(map(_bounded,weights))
            or abs(math.fsum(weights)-1)>1e-10 or type(samples) is not tuple):
        raise ValueError("current ranker or evidence")
    if not samples:
        return weights
    n = min(len(samples),32)
    rows = []
    for positive, negative, miss in samples:
        if (type(miss) is not bool or any(type(x) is not tuple or len(x)!=len(weights)
                                         or not all(map(_bounded,x)) for x in (positive, negative))):
            raise ValueError("pair")
        gaps = tuple(a-b for a,b in zip(positive,negative,strict=True))
        margin = math.fsum(a*b for a,b in zip(gaps,weights,strict=True))
        if abs(margin)>1e-12 and miss!=(margin<0):
            raise ValueError("incorrect ranking label")
        case = dict(margin=margin, miss=int(miss), spread=max(map(abs,gaps)),
                    agreement=sum(g>0 for g in gaps)/len(weights),n=n)
        rows.append((min(8.,max(0.,compute(expr["case"],case))),gaps,miss))
    err = sum(r[2] for r in rows)/len(rows)
    out = []
    for j,w in enumerate(weights):
        def mean(group=None, absolute=False):
            xs = [(m,abs(d[j]) if absolute else d[j]) for m,d,bad in rows
                  if group is None or group==bad]
            mass = math.fsum(t[0] for t in xs)
            return math.fsum(m*x for m,x in xs)/mass if mass else 0.
        context = dict(w=w,avg=mean(),mag=mean(absolute=True),bad=mean(True),good=mean(False),err=err,n=n)
        change = min(.5,max(-.5,compute(expr["edit"],context)))
        out.append(max(0.,min(1.,w+change)))
    total = math.fsum(out)
    return tuple(v/total for v in out) if total else weights
