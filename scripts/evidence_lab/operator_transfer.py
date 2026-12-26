"""Paired transfer of held decision learners under aligned and permuted feedback."""
from __future__ import annotations

from collections import Counter
from functools import lru_cache
from hashlib import sha256
from math import fsum, hypot, isfinite, sqrt
from statistics import stdev

from scripts.evidence_lab import run_feedback_operator as run

policy = run.policy
ACTIONS = policy.ACTIONS
METHODS = ("aligned", "shuffled", *ACTIONS, "empty", "empirical", "prior4", "all", "none", "install")
FIXED = ("empty", "empirical", "prior4", "all", "none")
G = range(6)
PATHS = tuple(map(str,run.PATHS))
COMPARISONS = ("g1", "g3", "empty", "empirical", "prior4", "install", "shuffled",
               *ACTIONS, "gain_g1", "gain_g3")
CRITICAL = 3.6004467144133496


def permute(rows, path):
    """The feature vector stays in place. Only benefits within its action move."""
    result = {}
    for key, data in rows.items():
        order = sorted(range(len(data)), key=lambda i: sha256(
            f"vf-operator-permute-v1|{path}|{key}|{i}".encode("ascii")).digest())
        result[key] = [(h,x,y,data[index][3]) for (h,x,y,_),index in zip(data,order,strict=True)]
    return result


def loss_matrix(histories, adaptation, groups):
    if (set(histories)!=set(PATHS) or any(len(h)!=5 for h in histories.values())
            or not groups or any(len(group)!=80 for group in groups)):
        raise ValueError("Invalid histories or external groups")
    feedback = policy.gains(adaptation)
    shuffled = {c:permute(feedback,c) for c in PATHS}
    levels = {name:{} for name in METHODS}
    outcome = {name:[Counter() for _ in G] for name in METHODS}
    per_group = [Counter(g) for g in groups]
    pooled = Counter()
    for group in per_group:
        pooled.update(group)
    full = len(groups)*80

    @lru_cache(None)
    def table(spec,key,path):
        rows = feedback if path is None else shuffled[path]
        return spec,policy.fit_one(spec,rows[key])

    @lru_cache(None)
    def score(key):
        model = None if type(key) is str else {k:table(*spec) for k,spec in zip(ACTIONS,key,strict=True)}
        raw, stats = {},Counter()
        decisions = {}
        for case,n in pooled.items():
            h,x,y,z = case
            query = h,x,y
            if query not in decisions:
                if key == "prior4":
                    b = x+4*h > 0
                    decisions[query] = b, b and x+y+4*h > 0
                elif key in ("all","none"):
                    decisions[query] = (key=="all",)*2
                else:
                    decisions[query] = policy.decide(model,h,x,y)
            b,c = decisions[query]
            actual = policy.costs(b,c,y,z)
            raw[case] = actual
            base = policy.action(x,y)
            diff = policy.costs(x>0,x>0 and x+y>0,y,z)-actual
            stats["offers"] += n
            stats["trials"] += b*n
            stats["retained"] += c*n
            stats["cost"] += n*actual
            stats[base+"_changed"] += n*((b,c)!=(x>0,x>0 and x+y>0))
            stats[base+"_corrected"] += n*(diff>0)
            stats[base+"_introduced"] += n*(diff<0)
            stats[base+"_savings"] += n*diff
        if stats["offers"] != full:
            raise ValueError("Opportunity count changed")
        return [sum(raw[k]*n for k,n in row.items())/(200*80) for row in per_group],stats

    empirical = {k:[1,100,1000,20,0,0] for k in ACTIONS}
    for path in PATHS:
        current,previous = policy.INITIAL,policy.INITIAL
        for name in METHODS:
            levels[name][path] = []
        for g in G:
            if g:
                event=histories[path][g-1]
                current=event["retained"]
                previous=event["proposal"] or previous
            for name in METHODS:
                program = {"empty":policy.INITIAL,"empirical":empirical,"install":previous}.get(name,current)
                key = name if name in ("prior4","all","none") else tuple(
                    (tuple(program[k]) if program[k] is not None else None, k,
                     path if program[k] is not None and name in ("shuffled",k) else None)
                    for k in ACTIONS)
                losses,stats = score(key)
                levels[name][path].append(losses)
                outcome[name][g].update(stats)
    return levels,{k:list(map(dict,v)) for k,v in outcome.items()}


def support(groups):
    counts = Counter()
    available = Counter()
    floor = 0
    for group in groups:
        rows = policy.gains(group)
        for key in ACTIONS:
            values = [r[-1] for r in rows[key]]
            for suffix,condition in (("_positive",max(values,default=0)>0),
                                     ("_negative",min(values,default=0)<0)):
                counts[key+suffix] += condition
            available[key] += sum(max(0,v) for v in values)
        floor += sum(policy.costs(x>0,x>0 and x+y>0,y,z) for h,x,y,z in group)
    n = sum(map(len,groups))
    return dict(groups=len(groups), opportunities=n, sign_groups=dict(counts),
                positive_capacity_pp={k:v/(n*200) for k,v in available.items()},
                perfect_switch_floor_pp=(floor-sum(available.values()))/(n*200))


def paired(rows):
    paths = [fsum(r)/len(r) for r in rows]
    groups = [fsum(z)/len(z) for z in zip(*rows,strict=True)]
    point = fsum(paths)/len(paths)
    p = stdev(paths)/sqrt(len(paths))
    q = stdev(groups)/sqrt(len(groups))
    width = hypot(p,q)*CRITICAL
    return dict(pp=point,adjusted=[point-width,point+width],path_se=p,group_se=q,
                by_path=paths,by_group=groups,
                leave_path=[(fsum(paths)-v)/(len(paths)-1) for v in paths],
                leave_group=[(fsum(groups)-v)/(len(groups)-1) for v in groups])


def difference(row,contrast):
    ref = row["aligned"][5]
    if contrast in ("gain_g1","gain_g3"):
        g = int(contrast[-1])
        return (row["shuffled"][5]-ref)-(row["shuffled"][g]-row["aligned"][g])
    if contrast in ("g1","g3"):
        return row["aligned"][int(contrast[-1])]-ref
    return row[contrast][5]-ref


def analyse(levels, info):
    n = info["groups"]
    if set(levels)!=set(METHODS) or n<2:
        raise ValueError("Incomplete comparison")
    for name,data in levels.items():
        if set(data)!=set(PATHS):
            raise ValueError("Incomplete path set")
        for path,curve in data.items():
            if len(curve)!=6 or any(len(row)!=n or any(type(x) not in (float,int)
                   or not isfinite(x) or not 0<=x<=100 for x in row) for row in curve):
                raise ValueError("Malformed loss vector")
            if name not in FIXED and curve[0]!=levels["empty"][path][0]:
                raise ValueError("Unequal initial rule")
            if name in FIXED and any(row!=data[PATHS[0]][0] for row in curve):
                raise ValueError("Control changed across generation or path")
    summaries = {name:[fsum(x for c in PATHS for x in data[c][g])/(len(PATHS)*n) for g in G]
                 for name,data in levels.items()}
    deltas = {k:[] for k in COMPARISONS}
    for path in PATHS:
        rows = [{name:[r[i] for r in data[path]] for name,data in levels.items()} for i in range(n)]
        for k in COMPARISONS:
            deltas[k].append([difference(row,k) for row in rows])
    estimates = {k:paired(v) for k,v in deltas.items()}
    # Under the mutually exclusive original actions the three effects sum exactly.
    for g in G:
        for c in PATHS:
            for i,z in enumerate(levels["aligned"][c][g]):
                added=fsum(levels[k][c][g][i]-z for k in ACTIONS)
                if abs(added-(levels["shuffled"][c][g][i]-z))>1e-10:
                    raise ValueError("Action effects not additive")
    alignment=[a-b for a,b in zip(summaries["shuffled"],summaries["aligned"],strict=True)]
    high=lambda k:estimates[k]["adjusted"][0]
    valid = (n>=200 and set(info["sign_groups"])=={k+s for k in ACTIONS for s in ("_positive","_negative")}
             and min(info["sign_groups"].values())>=20)
    useful = valid and all(high(k)>.01 for k in COMPARISONS[:7])
    all_three = useful and all(high(k)>0 for k in ACTIONS)
    sustained = all_three and high("gain_g1")>0 and high("gain_g3")>0 and all(
        summaries["aligned"][g]<=summaries["aligned"][g-1] and alignment[g]>=alignment[g-1]
        for g in range(2,6))
    return dict(means=summaries, alignment=alignment, contrasts=estimates,
                criteria=dict(support=valid, useful=useful, all_actions=all_three, sustained=sustained))
