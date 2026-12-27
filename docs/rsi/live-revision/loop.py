"""Write each successor conditional on the actual installed parent. Public numbers only."""
from collections import Counter
from fractions import Fraction as Q
import json
from pathlib import Path
import sys

import gate
import second_gate
import correction
import delivery
import delivery_bank
from reader import digest, require, save, wire

BASE = Path(__file__).resolve().parent
BANK = BASE.parents[3]/"lag-validation"/"pilot"
ARMS = ("linked","masked","reassigned")
SEQS = range(3)
ROUNDS = range(1,6)
SOURCE = "acce4c1f504bc00ac11d2457d38cf0a469b1913829b879a8a16bf4eed11cf4fa"
FILES = ("LOOP.md","loop.txt","loop.py","gate.py","second_gate.py","pilot.py",
         *("../version-links/"+s for s in ("correction.py","delivery_bank.py","edits.py",
           "calibrate.py","reader.py","delivery.py","exposure.py","check_revision.py")))


def read(path):
    return path.read_bytes().replace(b"\r\n",b"\n")


def registration():
    return dict(offers=SOURCE, files={name:digest(read(BASE/name)) for name in FILES},
                model=delivery.MODEL, effort=delivery.EFFORT, timeout=delivery_bank.TIMEOUT,
                characters=delivery.LIMIT, waves=[[slot(g,p,k) for p,k in wave]
                    for g in ROUNDS for wave in waves(g)])


def data():
    raw = read(gate.LINKS/"transfer_offers.json")
    require(digest(raw)==SOURCE,"wrong input")
    episodes = tuple(tuple(tuple(tuple(map(Q,r)) for r in w) for w in e) for e in json.loads(raw))
    require(len(episodes)==7 and all(len(e)==5 and all(len(w)==4 for w in e) for e in episodes),
            "pilot dimensions")
    return episodes


def slot(g,p,k):
    return f"g{g}-s{p}-" + ("common" if g==1 else k)


def waves(g):
    if g==1:
        return [[(p,ARMS[0]) for p in SEQS]]
    return [[(p,ARMS[(p+t+g)%3]) for p in SEQS] for t in range(3)]


def check(program, history, rows, chosen):
    past = tuple((h.early,h.tried,h.continuation,h.b,h.c) for h in history)
    for item, (x,y,b,c) in zip(chosen,rows,strict=True):
        a,k = second_gate.decide(program,past,x,y,b)
        require((a,k,b,c)==(item.tried,item.continuation,item.b,item.c),"gate disagreement")


def play(program,episode):
    truth = gate.run(program,episode)
    for i,rows in enumerate(episode):
        check(program,truth[:4*i],rows,truth[4*i:4*i+4])
    return truth


def reassign(episode):
    waves, crossing, changed = [], 0, 0
    for w in episode:
        ranking = sorted(range(4),key=lambda i:(sum(w[i][:2]),i))
        donor = dict(zip(ranking,reversed(ranking),strict=True))
        mixed = []
        for i,r in enumerate(w):
            other = w[donor[i]]
            crossing += (sum(r[:2])>0)!=(sum(other[:2])>0)
            changed += r[2:]!=other[2:]
            mixed.append(r[:2]+other[2:])
        waves.append(tuple(mixed))
    return tuple(waves),dict(crossing=crossing,changed=changed)


def report(observations):
    out = []
    for e in (0,1):
        for t in (0,1):
            rows = [h for h in observations if h.early==e and (h.b>0)==t]
            costs = [sum((h.costs()[k] for h in rows),Q()) for k in range(4)]
            gains = sum((h.gain for h in rows),Q())
            out.append([e,t,len(rows),sum(h.tried for h in rows),sum(h.action=="W" for h in rows),
                        *[round(float(x),8) for x in (*costs,gains)]])
    return out


def absolute(observations):
    return sum(gate.means(observations)[2:])/2


def contrast(incumbent, challenger):
    return tuple(a-b for a,b in zip(gate.means(challenger),gate.means(incumbent),strict=True))


def same_offer(incumbent, history, alt_histories, proposal):
    # Every gate sees the same pair, but retains its own past forecasts and choices.
    rules = dict(self=incumbent, fixed=gate.FIXED, initial=gate.START,
                 accept=dict(entry=1,keep=1),withdraw=dict(entry=1,keep=0),
                 refuse=dict(entry=0,keep=0))
    rows, audit = (proposal,), {}
    for name, rule in rules.items():
        previous = history if name=="self" else alt_histories.get(name,())
        outcome, = gate.batch(rule,previous,rows)
        check(rule,previous,rows,(outcome,))
        audit[name] = outcome
        if name!="self":
            alt_histories[name] = previous+(outcome,)
    return audit


class Line:
    def __init__(self, seq, arm, warmup):
        self.seq, self.arm = seq,arm
        self.program = gate.START
        self.previous = self.action = None
        self.history, self.alts = (), {}
        self.reports, self.path = [report(warmup)], []

    def ask(self):
        context = dict(sequence=self.seq,revision=len(self.path)+1,installed=self.program,
                       previous=self.previous,action=self.action,reports=self.reports)
        return read(BASE/"loop.txt").decode()+wire(context).decode()

    def step(self, reply, episode):
        g = len(self.path)+1
        old, new = self.program, reply["program"]
        require((new is None)==(reply["error"] is not None),"delivery status")
        control = play(old,episode)
        candidate = play(new,episode) if new is not None else control
        initial = absolute(control)
        row = dict(slot=slot(g,self.seq,self.arm),incumbent=old,base=str(initial),
                   before=gate.account(control),after=None,offers=None,decisions={})
        self.previous = new
        self.action = "F"
        realized = initial
        if new is not None:
            offers = contrast(control,candidate)
            choices = same_offer(old,self.history,self.alts,offers)
            actual = choices["self"]
            self.action = actual.action
            realized += actual.gain
            self.history += (actual,)
            if actual.action=="A":
                self.program = new
            row.update(after=gate.account(candidate),offers=list(map(str,offers)),
                       decisions={k:gate.pack(h) for k,h in choices.items()})
        if g < 5 and self.arm!="masked":
            shown = candidate
            if self.arm=="reassigned":
                wrong, switch = reassign(episode)
                shown = play(new or old,wrong)
                row["mapping"] = dict(**switch, different_report=report(shown)!=report(candidate))
            self.reports.append(report(shown))
        row.update(action=self.action,installed=self.program,realized=str(realized))
        self.path.append(row)

    def result(self, final):
        checkpoints = [gate.START]+[r["installed"] for r in self.path]
        scores = []
        for rule in checkpoints:
            obs = play(rule,final)
            scores.append(dict(value=str(sum(gate.means(obs))/4),audit=gate.account(obs)))
        return dict(path=self.path,reports=self.reports,readout=scores)


def budget(slots):
    counters = {}
    for k in delivery.COUNTERS:
        known = [r[k] for r in slots.values() if r[k] is not None]
        counters[k] = dict(known=sum(known),unknown=len(slots)-len(known))
    return dict(calls=len(slots),counters=counters,
                failures=dict(Counter(r["error"] for r in slots.values() if r["error"])),
                reconnects=sum(r["reconnections"] for r in slots.values()),
                https=sum(r["https_retry"] for r in slots.values()))


def run(episodes, batch):
    warmup = play(gate.START,episodes[0])
    lines = {(p,k):Line(p,k,warmup) for p in SEQS for k in ARMS}
    slots = {}
    for g in ROUNDS:
        questions = {}
        for (p,k),line in lines.items():
            prompt = line.ask()
            require(questions.setdefault(slot(g,p,k),prompt)==prompt,"common question changed")
        for wave in waves(g):
            prompts = {slot(g,p,k):questions[slot(g,p,k)] for p,k in wave}
            jobs = batch(prompts)
            require(prompts.keys()==jobs.keys() and not jobs.keys() & slots.keys(),"schedule")
            for key,row in jobs.items():
                require(row["prompt_sha256"]==digest(prompts[key]),"incorrect prompt")
            slots.update(jobs)
            if all(r["error"] for r in jobs.values()) or any(
                    delivery_bank.STOP.intersection(r["problems"]) for r in jobs.values()):
                return dict(stopped=True,budget=budget(slots),slots=slots,
                            partial={f"{p}-{k}":x.path for (p,k),x in lines.items()})
        for (p,k),line in lines.items():
            line.step(slots[slot(g,p,k)],episodes[g])
    return dict(stopped=False,budget=budget(slots),slots=slots,
                paths={f"{p}-{k}":x.result(episodes[6]) for (p,k),x in lines.items()})
