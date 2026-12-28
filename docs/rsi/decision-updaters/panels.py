"""Matched, reassigned and absent histories. Input is only the anonymous projection."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
from math import fsum
from pathlib import Path
import sys

from check_ridge import reference
from oracle import expected

HERE = Path(__file__).resolve().parent
PUBLIC = HERE.parent
LIB = HERE.parents[2]/"src"
sys.path.insert(0,str(LIB))
from agent.scientist.evidence_lab.decision_updater import (
    PARENTS, RIDGE, START, Updater, open_screen)
sys.path.pop(0)

ACTIONS = ("keep","install","restore")
ARMS = ("matched","reassigned","absent")
STARTS = ("word","local")
THRESHOLD = F(1,500)


def need(v):
    if not v:
        raise ValueError("Decision experiment invariant failed")


def sha(raw):
    return sha256(raw).hexdigest()


def pack(v):
    return json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def save(path,obj):
    raw = pack(obj)
    with path.open("xb") as f:
        f.write(raw)
    return sha(raw)


def mean(values):
    data = list(values)
    return fsum(data)/len(data)


def load(pin):
    raw = (HERE/"development.json").read_bytes()
    need(pin==sha(raw))
    panel = json.loads(raw)
    need(panel.keys()=={"prior","waves"} and len(panel["prior"])==2 and len(panel["waves"])==4)
    need(all(len(wave)>=2 for wave in panel["waves"]))
    return panel


def make(source,donor,prior,validate):
    need(len(source)==len(donor)==2)
    by_endpoint = []
    for k,((probs,truth),(_,other)) in enumerate(zip(source,donor,strict=True)):
        need(len(truth)==len(other)==16)
        terminal = other[12:]
        audits = []
        for initial in STARTS:
            active = open_screen(probs,truth[:12],prior[k],initial)
            audit = active.close(terminal)
            if validate:
                actual = dict(current=active.current,displaced=active.displaced,
                              options={o.action:list(o.features) for o in active.options},
                              loss={a:float(v) for a,v in audit.losses_by_action().items()})
                need(expected(probs,truth[:12]+terminal,prior[k],initial)==actual)
            audits.append(audit)
        by_endpoint.append(tuple(audits))
    return tuple(by_endpoint)


def paired(panel,validate=True):
    waves = []
    for records in panel["waves"]:
        half = len(records)//2
        wave = []
        for group in (records[:half],records[half:]):
            real,rotated = [],[]
            for i,s in enumerate(group):
                real.append(make(s,s,panel["prior"],validate))
                rotated.append(make(s,group[(i-1)%len(group)],panel["prior"],validate))
            wave.append((real,rotated))
        waves.append(wave)
    return waves


def checked_fit(rule,parent,history):
    policy = rule.fit(parent,history)
    other = reference(list(rule.examples(parent,history)))
    need(max(abs(x-y) for x,y in zip(policy.coefficients,other,strict=True))<1e-9)
    return policy


def evaluate(rule, support, target, check=False, parents=PARENTS, mode="warm"):
    """One result row per target journal, preserving both endpoints and starts."""
    need(mode in ("warm","cold","parent"))
    scores = [[] for _ in target]
    for k in range(2):
        for s in range(2):
            fit = [j[k][s] for j in support] if mode=="warm" else []
            for parent in parents:
                actor = checked_fit(rule,parent,fit) if check else rule.fit(parent,fit)
                for j,row in enumerate(target):
                    event = row[k][s]
                    state = event.screen
                    chosen = state.parent_choice(parent) if mode=="parent" else actor.choose(state)
                    losses = event.losses_by_action()
                    scores[j].append((k,s,parent,chosen,float(losses[chosen]),*event.errors(chosen)))
    return scores


def summary(scores,raw=False):
    """Loss, missed gains, bad installs, bad restores, total regret and action counts."""
    columns = [10000*mean(mean(t[i] for t in group) for group in scores) for i in range(4,9)]
    if not raw:
        columns = [round(v,5) for v in columns]
    counts = Counter(t[3] for group in scores for t in group)
    return [*columns,*[counts[a] for a in ACTIONS]]


def feedback(rule,wave,arm,previous=None,check=True):
    """No arm receives journal identities or individual outcomes. Refit on the proper half."""
    need(arm in ARMS)
    if arm=="absent":
        return None
    col = int(arm=="reassigned")
    support,target = (half[col] for half in wave)
    rows = evaluate(rule,support,target,check)
    reports = {"active":summary(rows),
               "parent":summary(evaluate(rule,support,target,mode="parent")),
               "cold":summary(evaluate(rule,support,target,mode="cold")),
               "ridge":summary(evaluate(RIDGE,support,target,check))}
    breakdown = {}
    for k in range(2):
        for s in range(2):
            subset = [[r for r in group if r[:2]==(k,s)] for group in rows]
            breakdown[f"{k}{s}"] = summary(subset)
    if previous:
        for key,program in previous.items():
            if program is not None:
                reports[key] = summary(evaluate(program,support,target,check))
    bins = {}
    for journal,group in zip(target,rows,strict=True):
        for k,s,parent,choice,loss,*errors in group:
            event = journal[k][s]
            paid = event.losses_by_action()
            for opt in event.screen.options:
                b,c,d,h,w,j,r = opt.features
                gain = float(paid["keep"]-paid[opt.action])
                gain_vs_choice = loss-float(paid[opt.action])
                key = f"{int(r)}{int(w)}{int(c>0)}{int(b>0)}"
                stats = bins.setdefault(key,[0,0,0,0.0,0.0,0.0])
                stats[0] += 1
                stats[1] += int(choice==opt.action)
                stats[2] += int(gain>0)
                stats[3] += gain
                stats[4] += gain_vs_choice
                stats[5] += opt.prior(parent)
    for t in bins.values():
        t[3:] = [round(v*10000/t[0],4) for v in t[3:]]
    return dict(models=reports,cohorts=breakdown,signals=bins)
