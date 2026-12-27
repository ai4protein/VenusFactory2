"""Causal evaluation of a pair of correction trees on a sealed offer wave."""
from dataclasses import dataclass
from fractions import Fraction as Q

from correction import decide
from reader import require


@dataclass(frozen=True)
class Outcome:
    early: bool
    tried: bool
    continuation: bool
    b: Q
    c: Q

    @property
    def target(self):
        return (self.b + self.c*self.continuation)/2

    @property
    def gain(self):
        return self.target if self.tried else Q()

    @property
    def action(self):
        return "R" if not self.tried else "A" if self.continuation else "W"

    def costs(self, hindsight=False):
        # Actual choice costs and fees for missed entry use different comparators.
        potential = (self.b+max(Q(),self.c))/2 if hindsight else self.target
        items = (max(Q(),potential)*(not self.tried), max(Q(),-potential)*self.tried,
                 max(Q(),self.c)/2*(self.action=="W"), max(Q(),-self.c)/2*(self.action=="A"))
        if hindsight:
            require(sum(items)==max(Q(),self.b,self.b+self.c)/2-self.gain,"regret")
        return items


def admissions(rule, history, signals):
    out = []
    for pair in signals:
        if pair is None:
            out.append(None)
            continue
        x,y = pair
        prior = tuple((h.target,h.tried) for h in history if h.early==(x+y>0))
        out.append(decide(rule["entry"],(x+y)/2,abs(x-y)/2,prior))
    return tuple(out)


def continuation(rule, history, signals, trials):
    out = []
    for pair,b in zip(signals,trials,strict=True):
        require((pair is None)==(b is None),"trial mismatch")
        if pair is None:
            out.append(None)
            continue
        x,y = pair
        prior = tuple((h.c,h.continuation) for h in history
                      if h.early==(x+y>0) and (h.b>0)==(b>0))
        out.append(decide(rule["keep"],(x+y+b)/3,abs(x-y)/2,prior))
    return tuple(out)


def wave(rule, history, offers, rotate=False):
    require(type(offers) is tuple and len(offers)==4 and
            all(r is None or (type(r) is tuple and len(r)==4 and
                all(type(t) is Q for t in r)) for r in offers),"invalid wave")
    signals = tuple(r[:2] if r else None for r in offers)
    entry = admissions(rule,history,signals)
    b = tuple(r[2] if r else None for r in offers)
    forced = continuation(rule,history,signals,b)
    active = [i for i,r in enumerate(offers) if r]
    donors = active[1:]+active[:1] if rotate else active
    index = dict(zip(active,donors,strict=True))
    assigned = tuple(b[index[i]] if i in index else None for i in range(4))
    learned = continuation(rule,history,signals,assigned)
    factual, feedback, records = [], [], []
    for i,r in enumerate(offers):
        if not r:
            records.append(None)
            continue
        j = index[i]
        early = sum(signals[i])>0
        truth = Outcome(early,entry[i],forced[i],*r[2:])
        seen = Outcome(early,entry[i],learned[i],*offers[j][2:])
        factual.append(truth)
        feedback.append(seen)
        records.append(dict(action=truth.action, forced=truth.continuation,
                            gain=str(truth.gain), costs=list(map(str,truth.costs(True))),
                            donor=j, changed=r[2:]!=offers[j][2:], across=early!=(sum(signals[j])>0),
                            learned_keep=seen.continuation))
    return tuple(factual), tuple(feedback), records


def summary(g,source,feedback):
    counts = [len(feedback),sum(h.tried for h in feedback),sum(h.action=="W" for h in feedback)]
    costs = [sum((h.costs()[i] for h in feedback),Q()) for i in range(4)]
    mean = sum((h.gain for h in feedback),Q())/4
    return [g,source,*counts,*[round(float(v),9) for v in (*costs,mean)]]
