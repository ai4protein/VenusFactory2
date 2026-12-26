"""Propose a gate from completed numerical bibliographic decisions.

No file access or state mutation. The policy used to collect the study is
unchanged. Only earlier offers and observations are valid fitting inputs.
"""
from . import lineage


def _intervals(origin, first, last, inequalities):
    """Return the nearest integer in each interval of unchanged decisions.

    Each test has form p > threshold * q with a nonnegative q. For q>0
    the first excluded integer is ceil(p/q), including negative p.
    """
    edges = {first, last+1}
    for p, q in inequalities:
        if q:
            cut = -((-p)//q)
            if first < cut <= last:
                edges.add(cut)
    boundaries = sorted(edges)
    for lower, end in zip(boundaries, boundaries[1:]):
        yield min(max(origin,lower),end-1)


def _moments(batch):
    total = sum(batch)
    return 16*total, sum(abs(16*v-total) for v in batch)


def _score(candidate, current, value):
    changes = [abs(a-b) for a,b in zip(candidate,current,strict=True)]
    return (-value,max(changes),sum(changes),*candidate)


def earnings(gate, observation):
    a,b,c = observation
    action = lineage.gate(gate,a,b)
    if action == "R":
        return 0
    return sum(b)+(sum(c) if action=="A" else 0)


def propose(gate, cases):
    """Choose an undominated historical correction with deterministic tie breaking."""
    if (type(gate) is not list or len(gate)!=3 or
            any(type(x) is not int or abs(x)>100 for x in gate) or gate[1]<0):
        raise ValueError("Expected an integer supervisory rule")
    if (type(cases) is not list or len(cases)>3 or
            any(type(case) is not tuple or len(case)!=3 or any(
                type(b) is not list or len(b)!=16 or any(type(v) is not int for v in b)
                for b in case) for case in cases)):
        raise ValueError("Expected up to three completed upgrades in groups of sixteen")
    if len(cases)<2:
        return gate.copy()
    floors = [earnings(gate,case) for case in cases]
    best = _score(gate,gate,sum(floors))
    stats = [(*_moments(a),*_moments(b),sum(b),sum(c)) for a,b,c in cases]
    admission = [(100*x,d) for x,d,*_ in stats]
    for u in _intervals(gate[0],-100,100,admission):
        enter = [p>u*q for p,q in admission]
        if any(not take and floor>0 for take,floor in zip(enter,floors,strict=True)):
            continue
        for w in range(101):
            continuation = [(100*(w*x+(100-w)*y),w*dx+(100-w)*dy)
                            for x,dx,y,dy,_,_ in stats]
            for v in _intervals(gate[2],-100,100,continuation):
                rewards = [(b+c*(p>v*q)) if take else 0 for take,(p,q),(*_,b,c)
                           in zip(enter,continuation,stats,strict=True)]
                if all(x>=floor for x,floor in zip(rewards,floors,strict=True)):
                    best = min(best,_score([u,w,v],gate,sum(rewards)))
    return list(best[-3:])
