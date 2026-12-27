"""Conditional paired effects over the untouched score outlets."""
from collections import Counter
from fractions import Fraction as Q
from random import Random

import comparators
from access import need
from procedure import (ARMS, CUMULATIVE, panel, returns)
from agent.scientist.evidence_lab.paired_review import ADMISSION, combine

SCALE = 2400
NBOOT = 20000


def milli(total, n):
    return round(1000*total/(SCALE*n), 8)


def units(number):
    value = number*SCALE
    need(value.denominator==1)
    return int(value)


def baseline(pilot, data):
    fit = comparators.learn(pilot)
    n = len(data["rows"])
    totals = Counter()
    for row in data["rows"]:
        totals.update(comparators.baselines(fit,row))
    return dict(loss={k:round(float(1000*v/n),8) for k,v in totals.items()},
                constant=str(fit[0]), shrink_weight=str(fit[1]))


def infer(vectors, roots, reps=NBOOT):
    """Resample whole components with a shared draw across paired contrasts."""
    members = {}
    for i,c in enumerate(roots):
        members.setdefault(c,[]).append(i)
    parts = list(members.values())
    sizes = list(map(len,parts))
    agg = {k:[sum(v[i] for i in block) for block in parts] for k,v in vectors.items()}
    samples = {k:[] for k in agg}
    rng = Random(217419)
    for _ in range(reps):
        take = rng.choices(range(len(parts)),k=len(parts))
        size = sum(sizes[j] for j in take)
        for k,v in agg.items():
            samples[k].append(milli(sum(v[j] for j in take),size*9))
    out = {}
    for k,v in vectors.items():
        values = sorted(samples[k])
        out[k] = dict(effect=milli(sum(v),9*len(roots)),
                      interval=[values[reps//40-1],values[39*reps//40-1]])
    return out


def predictions(series, initial, test):
    answers = {}
    for (line,arm), branch in series.items():
        start = initial[line]
        need(len(branch.receipts)==3)
        for g in range(4):
            event = branch.receipts[g-1] if g else None
            active = event.approved if g else start
            proposed = event.submitted if g else start
            methods = [("warm",active,{}), ("cold",active,dict(cold=True)),
                       ("common",active,dict(history_rule=CUMULATIVE)),
                       ("offer",proposed,{}),("restore",combine(start,active,ADMISSION),{})]
            for mode, rule, options in methods:
                decisions = branch.evaluate(rule,test,**options)
                if mode=="cold":
                    decisions = decisions*3
                need(len(decisions)==3)
                for h, choices in enumerate(decisions):
                    answers[arm,g,mode,line,h] = tuple(
                        (units(path), units(forced), int(v.entry), int(v.keep))
                        for item,v in zip(test.targets,choices,strict=True)
                        for path,forced in [returns(v,item)])
    return answers


def vectors(scores, n):
    keys = {(arm,g,mode) for arm,g,mode,_,_ in scores}
    def aggregate(key,column):
        sub = [scores[(*key,line,h)] for line in range(3) for h in range(3)]
        return [sum(row[i][column] for row in sub) for i in range(n)]
    return {(*k,j):aggregate(k,j) for k in keys for j in range(4)}


def contrasts(v):
    def take(arm, g=3, mode="warm", j=0):
        return v[arm,g,mode,j]
    def diff(a,b):
        return [x-y for x,y in zip(a,b,strict=True)]
    def learning(arm, g, mode="warm"):
        return diff(take(arm,g,mode),take(arm,g,"cold"))
    best = take("aligned")
    delta = learning("aligned",3)
    common = learning("aligned",3,"common")
    return dict(frozen=diff(best,take("aligned",0)),
                reassigned=diff(best,take("reassigned")), unaided=diff(best,take("unaided")),
                learn_frozen=diff(delta,learning("aligned",0)),
                learn_reassigned=diff(delta,learning("reassigned",3)),
                learn_unaided=diff(delta,learning("unaided",3)),
                warm_start=delta,
                cold_change=diff(take("aligned",3,"cold"),take("aligned",0,"cold")),
                fixed_actions=diff(common,learning("aligned",0,"common")),
                forced=diff(take("aligned",3,"warm",1),take("aligned",0,"warm",1)),
                retention=diff(best,take("aligned",3,"restore")),
                first=diff(take("aligned",1),take("aligned",0)),
                second=diff(take("aligned",2),take("aligned",1)),
                third=diff(best,take("aligned",2)))


def sensitivity(scores, n):
    result = {}
    for name, index in (("writer",3),("support",4)):
        out = []
        for omit in range(3):
            keys = {k[:3] for k in scores}
            v = {}
            for key in keys:
                cells = [row for k,row in scores.items() if k[:3]==key and k[index]!=omit]
                need(len(cells)==6)
                for j in (0,1):
                    v[(*key,j)] = [sum(r[i][j] for r in cells) for i in range(n)]
            out.append({k:milli(sum(x),n*6) for k,x in contrasts(v).items()})
        result[name] = out
    return result


def behavior(scores, n):
    total = {}
    for target in ("reassigned","unaided","initial"):
        rows = []
        for g in range(4):
            counter = Counter()
            for line in range(3):
                for h in range(3):
                    left = scores["aligned",g,"warm",line,h]
                    right = scores["aligned" if target=="initial" else target,
                                   0 if target=="initial" else g,"warm",line,h]
                    for a,b in zip(left,right,strict=True):
                        counter.update(n=1, entry=int(a[2]!=b[2]), forced=int(a[3]!=b[3]),
                                       action=int((a[2],a[2]*a[3])!=(b[2],b[2]*b[3])),
                                       helps=int(a[0]>b[0]), harms=int(a[0]<b[0]))
            need(counter["n"]==9*n)
            rows.append(dict(counter))
        total[target]=rows
    return dict(total)


def analyse(series, initial, data, pilot, valid, *, reps=NBOOT):
    test = panel(data)
    n = len(test.targets)
    scores = predictions(series, initial, test)
    v = vectors(scores,n)
    diffs = contrasts(v)
    result = infer(diffs,data["groups"],reps)
    base = baseline(pilot,data)
    reference = sum(comparators.score(r,Q(1,4),Q(1,4)) for r in data["rows"])/n
    forced = sum(comparators.loss(Q(1,4),r[3]) for r in data["rows"])/n
    profiles = {}
    for arm in ARMS:
        profiles[arm] = []
        for g in range(4):
            overview = {}
            for mode in ("warm","cold","common","offer","restore"):
                key = (arm,g,mode)
                net = sum(v[(*key,0)])
                common = sum(v[(*key,1)])
                total = n*9
                actual_keep = sum(r[2]*r[3] for i in range(3) for h in range(3)
                                  for r in scores[(*key,i,h)])
                overview[mode] = dict(gain=milli(net,total),
                    loss=round(float(1000*(reference-Q(net,SCALE*total))),8),
                    forced_loss=round(float(1000*(forced-Q(common,SCALE*total))),8),
                    enter=sum(v[(*key,2)]), actual_keep=actual_keep,
                    rollback=sum(v[(*key,2)])-actual_keep, forced_keep=sum(v[(*key,3)]))
            profiles[arm].append(overview)
    revision = {}
    for arm in ARMS:
        revision[arm] = []
        for g in range(1,4):
            prior = sum(v[arm,g-1,"warm",0])
            events = [series[i,arm].receipts[g-1] for i in range(3)]
            same = sum(event.submitted==(initial[i] if g==1 else series[i,arm].receipts[g-2].approved)
                       for i,event in enumerate(events))
            revision[arm].append(dict(
                submitted_minus_parent=milli(sum(v[arm,g,"offer",0])-prior,9*n),
                approved_minus_parent=milli(sum(v[arm,g,"warm",0])-prior,9*n),
                same_as_parent=same,decisions=dict(Counter(event.decision for event in events))))
    def positive(keys):
        return all(result[k]["interval"][0]>0 for k in keys)
    transfer = len(valid)==3 and positive(("frozen","reassigned","unaided"))
    learning = transfer and positive(("learn_frozen","learn_reassigned","learn_unaided")) and (
        result["warm_start"]["effect"]>0 and result["cold_change"]["effect"]>=0)
    per_k = {}
    for k in range(4):
        ids = [i for i,row in enumerate(data["rows"]) if row[0]==k]
        per_k[str(k)] = dict(n=len(ids),effects={name:milli(sum(v[i] for i in ids),9*len(ids))
                                         for name,v in diffs.items()} if ids else {})
    return dict(n=n, components=len(set(data["groups"])), transfer=transfer, learning=learning,
                increments_positive=all(result[k]["effect"]>0 for k in ("first","second","third")),
                profiles=profiles, revisions=revision, intervals=result, controls=base, by_initial_count=per_k,
                disagreements=behavior(scores,n), leave_one_out=sensitivity(scores,n),
                excess_loss=round(profiles["aligned"][3]["warm"]["loss"]-min(base["loss"].values()),8))
