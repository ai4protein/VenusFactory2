"""Exploratory version transfer and program-library diagnosis on development only."""
from collections import Counter
from fractions import Fraction as F
from itertools import combinations
import json
import sys

from replay import (HERE, PRIOR, START, Program, act, hits, menus, need, pack, rounded,
                    save, sha, validate)


def average(items):
    data = list(items)
    return sum(data,F(0))/len(data)


def number(x):
    return rounded(float(x))


def specialist(i):
    """Compile an ordinary ranker into the established two-expression language."""
    need(type(i) is int and 0<=i<4)
    return Program({"mix":"wbcl"[i],"gate":"r" if i==0 else ["sub",1,"r"]})


def compare(values):
    n = len(values)
    total = sum(values,F())
    single = [(total-x)/(n-1) for x in values]
    return dict(gain=number(total/n),sign=[sum(x>0 for x in values),values.count(0),sum(x<0 for x in values)],
                omit=list(map(number,[min(single),max(single)])),
                flip_two=sum((total-a-b)*total<0 for a,b in combinations(values,2)))


def screening(task,programs,order,extras):
    for ranks,y in task:
        need(y is not None)
        validate(ranks,y)
    target,y = task[2]
    chart = [act(p,task,True) for p in programs]
    selected = [c.pair() for c in chart]
    for i,k in enumerate(extras):
        need(set(selected[k])==set(target[i][:2]))
    values = [hits(pair,y) for pair in selected]
    ranked = [max(values[i] for i in m) for m in order]
    char = target[2][:2]
    best = max(ranked)
    options = {tuple(sorted(pair)) for m in order for k in m
               for pair in (chart[k].current,chart[k].proposal,chart[k].previous) if pair is not None}
    fixed = hits(char,y)
    offered = max(hits(pair,y) for pair in options)
    need(offered>=best)
    rank,y0 = task[0]
    margin = hits(rank[2][:2],y0)-hits(rank[0][:2],y0)
    return dict(returns=values,local=average(ranked),any=best,fixed=fixed,
                missing_pair=all(set(selected[i])!=set(char) for m in order for i in m),
                missing_score=fixed>best,missing_option=fixed>offered,
                margin="lead" if margin>0 else "tie" if margin==0 else "trail")


def waves(sizes,omit):
    batches = [[] for _ in range(4)]
    for j in sorted((j for j in range(len(sizes)) if j!=omit),key=lambda j:-sizes[j]):
        k = min(range(4),key=lambda k:(sum(sizes[x] for x in batches[k]),len(batches[k]),k))
        batches[k].append(j)
    need(all(batches))
    return batches


def learner(data,library,initial,sizes,omit):
    """Scores only for training journals. Output indices for separate evaluation."""
    groups = waves(sizes,omit)
    stack = [initial]
    used = []
    steps = []
    for batch in groups:
        used.extend(batch)
        def score(index,group=used):
            return sum((data[j][index] for j in group),F())
        challengers = [i for i in library if i not in stack[-2:]]
        offer = max(challengers,key=lambda i:score(i,batch))
        moves = {"keep":stack[-1]}
        if len(stack)>1:
            moves["restore"] = stack[-2]
        moves["install"] = offer
        action = max(moves,key=lambda a:score(moves[a]))
        if action=="restore":
            stack.pop()
        elif action=="install":
            stack.append(offer)
        steps.append(dict(move=action,chosen=stack[-1],choices=moves))
    # Use the same training data for an unrestricted static winner.
    return steps,max(library,key=lambda i:sum((data[j][i] for j in used),F()))


def crossfit(data,library,initial,sizes):
    histories = []
    static = []
    indices = []
    for j,group in enumerate(data):
        steps,best = learner(data,library,initial,sizes,j)
        histories.append(steps)
        indices.append(best)
        static.append(group[best])
    def wave(g):
        chosen = []
        moves = {name:dict(n=0,harm=0,regret=0) for name in ("keep","install","restore")}
        for group,history in zip(data,histories,strict=True):
            step = history[g]
            choice = group[step["chosen"]]
            chosen.append(choice)
            record = moves[step["move"]]
            record["n"] += 1
            keep = group[step["choices"]["keep"]]
            best = max(group[i] for i in step["choices"].values())
            record["harm"] += int(choice<keep if step["move"]!="keep" else best>keep)
            record["regret"] += int(choice<best)
        return dict(score=number(average(chosen)),moves=moves,
                    chosen=[h[g]["chosen"] for h in histories])
    return dict(steps=[wave(g) for g in range(4)],static=number(average(static)),
                static_indices=indices)


def transfer(data,index):
    by_arm = {}
    for record in json.loads((PRIOR/"programs.json").read_bytes())["lines"]:
        by_arm.setdefault(record["arm"],[]).append([index[Program(p)] for p in record["programs"]])
    return {arm:[number(average(average(row[line[g]] for line in lines) for row in data))
                 for g in range(5)] for arm,lines in by_arm.items()}


def examine(blocks):
    groups = menus()
    archive = list(dict.fromkeys(p for opts,*_ in groups for p in opts))
    added = [specialist(i) for i in range(4)]
    programs = list(dict.fromkeys(archive+added))
    index = {p:i for i,p in enumerate(programs)}
    order = [tuple(index[p] for p in opts) for opts,*_ in groups]
    extras = [index[p] for p in added]
    journals = [[screening(t,programs,order,extras) for t in group] for group in blocks]
    data = [[average(r["returns"][i] for r in group) for i in range(len(programs))]
            for group in journals]
    flat = [row for g in journals for row in g]
    scores = {k:[average(row[k] for row in g) for g in journals] for k in ("fixed","local","any")}
    comparisons = {}
    for k in ("local","any"):
        diffs = [a-b for a,b in zip(scores["fixed"],scores[k],strict=True)]
        comparisons[k] = dict(score=number(average(scores[k])),**compare(diffs),
                              micro=number(average(row["fixed"]-row[k] for row in flat)))
    missing = {}
    for k in ("missing_pair","missing_score","missing_option"):
        subset = [row for row in flat if row[k]]
        missing[k] = dict(blocks=len(subset),journals=sum(any(r[k] for r in g) for g in journals),
                          support=dict(Counter(r["margin"] for r in subset)))
    sizes = list(map(len,journals))
    methods = {name:crossfit(data,library,index[START],sizes) for name,library in (
        ("archive",list(range(len(archive)))),("specialists",extras),
        ("combined",list(range(len(programs)))))}
    return dict(catalog=[p.export() for p in programs],specialist_indices=extras,
                support=dict(Counter(r["margin"] for r in flat)),missing=missing,
                comparators=comparisons,scores=[number(average(v)) for v in zip(*data,strict=True)],
                trajectories=transfer(data,index),methods=methods)


def run(create=False):
    raw = (HERE/"blocks.json").read_bytes()
    need(sha(raw)=="7a247902b01b352eeb4096c2d6481e1e79627813d197181500341ff2b6da8c95")
    outcome = examine(json.loads(raw))
    dest = HERE/"diagnosis.json"
    if create:
        save(dest,outcome)
    need(dest.read_bytes()==pack(outcome))
    print(sha(pack(outcome)))


if __name__=="__main__":
    need(sys.argv[1:] in (["--write"],["--check"]))
    run(sys.argv[1:]==["--write"])
