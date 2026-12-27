"""Two-stage decisions with exact, delayed, full-information learning."""
from dataclasses import dataclass
from fractions import Fraction as Q
from pathlib import Path
import sys

LINKS = Path(__file__).resolve().parent.parent/"version-links"
sys.path.insert(0,str(LINKS))
import correction
from exposure import Outcome
from reader import require, wire

START = {k:["add","u",["mul","n","avg"]] for k in ("entry","keep")}
FIXED = dict(entry="u", keep="u")


def score(tree, u, d, records):
    size = len(records)
    scale = (abs(u)+d+sum(abs(z) for z,_ in records))/(size+1) or Q(1)
    def unit(z):
        return correction._clip(z/scale, 8)
    values = {k:Q() for k in correction.FIELDS}
    values.update(u=unit(u), d=unit(d), n=Q(min(size,32)))
    for target, choice in records:
        z = unit(target)
        values["avg"] += z/size
        values["mag"] += abs(z)/size
        values["under"] += (not choice)*max(Q(),z)/size
        values["over"] += choice*max(Q(),-z)/size
        values["rate"] += Q(choice,size)
        values["last"] = z
    return correction._compute(correction._compile(tree),values)


@dataclass(frozen=True)
class Sealed:
    history: tuple
    stage: str

    def __post_init__(self):
        require(type(self.history) is tuple and all(type(h) is Outcome for h in self.history)
                and self.stage in ("entry","keep"),"invalid past")

    def choices(self, program, signals, trials=None):
        require(type(signals) is tuple and len(signals) and all(type(a) is tuple and len(a)==2
                and all(type(v) is Q for v in a) for a in signals),"signals")
        entering = self.stage == "entry"
        require((trials is None) if entering else
                type(trials) is tuple and len(trials)==len(signals) and all(type(t) is Q for t in trials),
                "trial visibility")
        out = []
        for i,(x,y) in enumerate(signals):
            same = [h for h in self.history if h.early == (x+y>0)]
            if entering:
                u = (x+y)/2
                records = [(h.target,h.tried) for h in same]
            else:
                b = trials[i]
                u = (x+y+b)/3
                records = [(h.c,h.continuation) for h in same if (h.b>0)==(b>0)]
            out.append(score(program[self.stage],u,abs(x-y)/2,records)>0)
        return tuple(out)


def batch(program, history, rows):
    """Seal every entry before providing any b and every continuation before any c."""
    require(type(rows) is tuple and rows and all(type(r) is tuple and len(r)==4
            and all(type(t) is Q for t in r) for r in rows), "offers")
    signals = tuple(r[:2] for r in rows)
    entries = Sealed(history,"entry").choices(program,signals)
    kept = Sealed(history,"keep").choices(program,signals,tuple(r[2] for r in rows))
    return tuple(Outcome(x+y>0,trial,keep,b,c) for (x,y,b,c),trial,keep
                 in zip(rows,entries,kept,strict=True))


def run(program, episode):
    require(wire(correction.parse(wire(program).decode()))==wire(program),"invalid program")
    require(len(episode)==5 and all(len(w)==4 for w in episode),"panel shape")
    history = ()
    for rows in episode:
        history += batch(program, history, rows)
    return history


def means(history):
    require(len(history)==20,"incomplete panel")
    return tuple(sum(h.gain for h in history[i:i+4])/4 for i in range(4,20,4))


def pack(h):
    return [h.early,h.tried,h.continuation,str(h.b),str(h.c)]


def account(history):
    """Realized value and hindsight regret, plus distinct nonadditive prediction errors."""
    pay = sum((z.gain for z in history), Q())
    best = sum((max(Q(),z.b,z.b+z.c) for z in history), Q())/2
    regret = [sum((h.costs(True)[k] for h in history),Q()) for k in range(4)]
    require(sum(regret)+pay==best,"regret identity")
    return dict(gain=str(pay), ceiling=str(best), regret=list(map(str,regret)),
                actions="".join(z.action for z in history),
                forced="".join(str(int(z.continuation)) for z in history),
                missed=sum(not h.tried and h.target>0 for h in history),
                harmful_trial=sum(h.tried and h.target<0 for h in history),
                premature=sum(h.action=="W" and h.c>0 for h in history),
                harmful_keep=sum(h.action=="A" and h.c<0 for h in history))
