"""Strong fixed alternatives on original probability scale. No review data fitted."""
from collections import Counter
from fractions import Fraction as Q

from access import need
from pilot import evidence


def forecasts(row):
    return Q(1,4), Q(row[0]+1,5)


def loss(p,y):
    return p*p + (1-2*p)*Q(y,3)


def score(row,p,q):
    return (loss(p,row[2])+loss(q,row[3]))/2


def learn(rows):
    """All hyperparameters selected exclusively on the earlier feasibility screen."""
    need(len(rows)>0)
    constant = Q(sum(map(sum,rows)),12*len(rows))
    def fit(k):
        return sum(score(row,p,p) for row in rows
                   for p in (constant+(forecasts(row)[1]-constant)*Q(k,100),))
    weight = Q(min(range(101),key=fit),100)
    z = Counter()
    simple = Counter()
    data = evidence(rows)
    for (k,s,t,_), (_,b,c) in zip(rows,data,strict=True):
        z[k,s,t] += c
        simple[k] += b+c
    entry = Counter()
    for (k,s,t,_), (_,b,c) in zip(rows,data,strict=True):
        entry[k,s] += b+c*(z[k,s,t]>0)
    return constant, weight, simple, entry, z


def baselines(fitted,row):
    p, q = forecasts(row)
    k, s, t, _ = row
    constant, weight, simple, entry, z = fitted
    mixture = (p+q)/2
    shrink = constant+(q-constant)*weight
    earlier = Q(1+k+s,8)
    later = Q(1+k+s+t,11)
    def choose(prob):
        return abs(q-prob) < abs(p-prob)
    def switch(a,h):
        return score(row,q if a else p,q if a and h else p)
    a, b, _ = evidence([row])[0]
    return dict(quarter=score(row,p,p), local=score(row,q,q),
                mixture=score(row,mixture,mixture), pooled=score(row,constant,constant),
                shrinkage=score(row,shrink,shrink), last=switch(a>0,b>0),
                cumulative=switch(a>0,a+b>0), beta=switch(choose(earlier),choose(later)),
                initial=switch(simple[k]>0,True), conditional=switch(entry[k,s]>0,z[k,s,t]>0))
