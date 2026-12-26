"""Cross-fit utility of historical learner updates on binary document review."""
from collections import Counter, defaultdict
from fractions import Fraction
from functools import lru_cache
from itertools import permutations
from hashlib import sha256
from pathlib import Path
import json


HERE = Path(__file__).resolve().parent
UNIT = 10**9
BRANCHES = ("reject","accept","rollback")


def payload(name, digest):
    b = (HERE/name).read_bytes().replace(b"\r\n",b"\n")
    if sha256(b).hexdigest() != digest:
        raise ValueError("Input mismatch")
    return json.loads(b)


def sign(x):
    return (x>0)-(x<0)


def action(x, y):
    return "reject" if x <= 0 else "accept" if x+y>0 else "rollback"


def payoff(k, x, y, z):
    return y+int(x+y>0)*z if k=="reject" else -z if k=="accept" else z


def cases(costs, out):
    if not 0 < len(set(out)) == len(out) < 19:
        raise ValueError("Bad fold")
    fit = [i for i in range(20) if i not in out]
    train, test = [], {i:[] for i in out}
    for a,b in permutations(sorted(k for k in costs if k!="prior"), 2):
        obs = [tuple(costs[a][3*i+j]-costs[b][3*i+j] for j in range(3)) for i in range(20)]
        ref = sum(sum(obs[i]) for i in fit)
        for i in fit:
            h = round(Fraction(ref-sum(obs[i]),3*UNIT*(len(fit)-1)))
            x,y,z = obs[i]
            k = action(x,y)
            train.append((k,h,x,0 if k=="reject" else y,payoff(k,x,y,z)))
        outer = round(Fraction(ref,3*UNIT*len(fit)))
        for i in out:
            test[i].append((outer,*obs[i]))
    return train,test


def keys(spec,h,x,y):
    mask,dh,dx,_,_,back = spec
    digits = (sign(h), min(5,abs(h)//dh), sign(x), min(5,abs(x)//(dx*UNIT)),
              sign(y), min(5,abs(y)//(dx*UNIT)), sign(x+y))
    index = tuple(v for i,v in enumerate(digits) if mask & (1<<i))
    yield index
    if back:
        while index:
            index=index[:-1]
            yield index


def assessor(train):
    lookup = {b:[] for b in BRANCHES}
    for k,h,x,y,gain in train:
        lookup[k].append((h,x,y,gain))

    @lru_cache(None)
    def fit(k,spec):
        sums,counts = Counter(),Counter()
        for h,x,y,gain in lookup[k]:
            for key in keys(spec,h,x,y):
                sums[key]+=gain
                counts[key]+=1
        return {key:sums[key]>n*spec[4]*UNIT for key,n in counts.items() if n>=spec[3]}

    def cost(rule,rows):
        total=0
        for h,x,y,z in rows:
            k=action(x,y)
            spec=tuple(rule[k])
            flags=fit(k,spec)
            switch=next((flags[q] for q in keys(spec,h,x,y if x>0 else 0) if q in flags),False)
            trial=(x>0 or switch)
            if x<=0:
                retain=trial and x+y>0
            else:
                retain=(x+y>0)!=switch
            total += max(0,y,y+z)-trial*y-retain*z
        return total
    return cost


def gains(costs, offers, out):
    train,test=cases(costs,out)
    score=assessor(train)
    return {i:{k:score(a,rows)-score(b,rows) for k,(a,b) in offers.items()}
            for i,rows in test.items()}


def assess(costs,offers):
    matrix={j:gains(costs,offers,[j])[j] for j in range(20)}
    vec={k:tuple(matrix[j][k] for j in range(20)) for k in offers}
    distinct={int(k.split("-")[0]) for k,v in vec.items() if any(v)}
    triples=[]
    evidence=defaultdict(list)
    for t in range(6):
        ids=list(range(t*3,t*3+3))
        batch=gains(costs,offers,ids)
        triples.append(batch)
        for key in offers:
            path=int(key.split("-")[0])
            x,y,z=(batch[i][key] for i in ids)
            k=action(x,y)
            s=sign(payoff(k,x,y,z))
            evidence[k,s].append((t,path))
    support={}
    passed=True
    for k in BRANCHES:
        support[k]={}
        for s in (-1,0,1):
            v=evidence[k,s]
            paths=len({q[1] for q in v})
            groups=len({q[0] for q in v})
            support[k][str(s)]=dict(n=len(v),paths=paths,triples=groups)
            if s and (groups<4 or paths<8):
                passed=False
    return dict(matrix=matrix,triples=triples,raw_denominator_bp=2*56*UNIT,
                changed=sum(any(v) for v in vec.values()),changed_paths=len(distinct),
                both=sum(min(v)<0<max(v) for v in vec.values()),unique=len(set(vec.values())),
                support=support,pass_support=passed)


def run():
    costs=payload("corrected.json","c46488eb9f9c519408fdbde701f5bd730539f468e603a22452f860f89bd85bf7")["panel"]
    offers=payload("offers.json","1e4326656650f2c25db91394e1dd1e5271fe179594f80958c25a9e05d941c490")
    assert len(offers)==48 and all(len(v)==60 for v in costs.values())
    return assess(costs,offers)


if __name__=="__main__":
    print(json.dumps(run(),indent=2,sort_keys=True))
