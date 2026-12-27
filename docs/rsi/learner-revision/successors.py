"""Counterfactual votes on matched replacement offers. No access to the writer."""
from collections import Counter
from fractions import Fraction as Q
import json

import operator_pilot as op
import operator_rules as core
import operator_readout as readout
import refit as f
from refit import mean, require
from requests_numeric import wire, digest
from reader import save

ALL = ("adjusted","title","both")
PREFIX = ("R","W","A")
OLD = "installed"
AGES = range(6)


def challenges(read,paths,subject):
    result = {}
    for donor,arm in op.PATHS:
        if donor==subject:
            continue
        name = f"{donor}-{arm}"
        def change(i,model):
            chain = read["paths"][name]
            def value(k):
                return Q(read["stats"][k][model]["gain"])
            return value(chain["submitted"][i+1])-value(chain["installed"][i])
        rows = paths[name]
        deltas = {m:[change(i,m) for i in range(5)] for m in core.MODELS}
        deltas["both"] = [mean(pair) for pair in zip(*deltas.values(),strict=True)]
        require(len(rows)==5,"length")
        result[name] = rows,deltas
    return result


def votes(judge,rows,reset):
    history = ()
    for row in rows:
        if row["offers"] is None:
            yield None
            continue
        offers = tuple(map(Q,row["offers"]))
        outcome, = core.decide(judge,() if reset else history,(offers,))
        yield outcome
        history += (outcome,)


def contribution(vote,deltas):
    row = Counter()
    if vote is None:
        require(not any(deltas.values()),"failed call changed the diagnostic")
        row["F"] = Q(1)
        return row
    action,b,c = vote.action,vote.b,vote.c
    best = max(Q(),b,b+c)/2
    regret = best-vote.gain
    require(regret>=0, "excess gain")
    row[action] = Q(1)
    row.update(gain=vote.gain,potential=best,regret=regret)
    row["regret_"+action] = regret
    signed = (b+vote.continuation*c)/2
    for name,loss in (
        ("missed_trial",signed if action=="R" else Q()),
        ("bad_trial",-signed if action!="R" else Q()),
        ("early_exit",c/2 if action=="W" else Q()),
        ("bad_keep",-c/2 if action=="A" else Q()),
    ):
        row[name] = max(Q(),loss)
        row[name+"_count"] = Q(loss>0)
    for m,d in deltas.items():
        value = (action=="A")*d
        row[m+"_proposal"] = d
        row[m+"_value"] = value
        row[m+"_missed"] = max(Q(),d-value)
        row[m+"_harmful"] = max(Q(),-value)
        row[m+"_opportunity"] = max(Q(),d)
    return row


def judge_on(judge,tasks,reset,independent=None):
    totals = Counter()
    answers = {}
    seen = set()
    for name,(rows,changes) in tasks.items():
        decisions = list(votes(judge,rows,reset))
        actions = ["F" if v is None else v.action for v in decisions]
        answers[name] = "".join(actions)
        part = Counter()
        for i,(r,v) in enumerate(zip(rows,decisions,strict=True)):
            item = contribution(v,{k:changes[k][i] for k in ALL})
            weight = Q(1,3) if i else Q(1)
            for key,x in item.items():
                part[key] += x*weight
            if r["slot"] in seen:
                require(i==0,"unexpected shared slot")
                continue
            seen.add(r["slot"])
            for key,x in item.items():
                totals[key] += x*weight
        if independent:
            require(actions==independent.check(judge,rows,reset),"independent vote")
            for m in ALL:
                alt = independent.scores(actions,rows,changes[m])
                for k in ("gain","regret","value","missed","harmful"):
                    require(alt[k]==part[k if k in {"gain","regret"} else m+"_"+k],"independent cost")
    require(len(seen)==26 and sum(totals[k] for k in "RWAF")==10,"effective slots")
    require(totals["regret"]==totals["potential"]-totals["gain"]==
            sum(totals["regret_"+k] for k in PREFIX),"partition")
    for m in ALL:
        totals[m+"_value"] += Q()
        require(totals[m+"_opportunity"]-totals[m+"_value"]==
                totals[m+"_missed"]+totals[m+"_harmful"],"selection value")
    for key in ("regret","gain","potential",*"RWAF"):
        totals[key] += Q()
    return dict(actions=answers,scores={k:str(Q(v)/10) for k,v in totals.items()})


def signatures(trees):
    trial = core.build(range(40,50))
    changes = {}
    for key,program in trees.items():
        work = core.play(program,trial)
        weights,actions = [],[]
        for model in core.MODELS:
            for step in work["steps"][model]:
                weights.append(step["weights"])
                for _,entry,keep,_,_ in step["votes"]:
                    actions.append("R" if not entry else "A" if keep else "W")
        changes[key] = weights,actions
    return changes


def behavior(start,finish,reference,proposed,sign):
    def count(before,after):
        return sum(x!=y for x,y in zip(before,after,strict=True))
    w,a = sign[start]
    v,b = sign[finish]
    ballots = lambda data: "".join(chain if i%3==0 else chain[1:] for i,chain in
                                    enumerate(data["actions"].values()))
    return dict(program=start!=finish,weights=count(w,v),lower=count(a,b),
                successors=count(ballots(reference),ballots(proposed)))


def summarize(ids,results):
    first = results[ids[0]]["scores"]
    series = []
    for key in ids:
        now = results[key]["scores"]
        score = dict(regret=now["regret"],gain=now["gain"])
        for m in ALL:
            k = m+"_value"
            score[k] = now[k]
            score[m+"_selection"] = str(Q(now[k])-Q(first[k]))
        series.append(score)
    return series


def analysis(report,read,independent=None):
    require(read["source"]==digest(wire(report)),"different trial")
    trees = {k:read["trees"][k] for k in read["values"]}
    sign = signatures(trees)
    paths = read["paths"]
    results = {}
    for reset in (False,True):
        totals,rows = {},{}
        for p in op.SEQS:
            tasks = challenges(read,report["paths"],p)
            def evaluate(k):
                program = trees[k]
                key = digest(wire([p,core.permits(program)]))
                if key not in totals:
                    totals[key] = judge_on(program,tasks,reset,independent)
                return key
            for arm in op.ARMS:
                name = f"{p}-{arm}"
                record = rows[name] = {}
                for mode in readout.MODES:
                    programs = paths[name][mode]
                    ids = [evaluate(k) for k in programs]
                    changes = [behavior(paths[name][OLD][i-1],programs[i],
                                         totals[evaluate(paths[name][OLD][i-1])],totals[ids[i]],sign)
                               for i in range(1,6)]
                    record[mode] = dict(judges=ids,changes=changes,series=summarize(ids,totals))
        means = {}
        for mode in readout.MODES:
            means[mode] = {}
            for arm in op.ARMS:
                trios = [rows[f"{p}-{arm}"][mode]["series"] for p in op.SEQS]
                means[mode][arm] = [{k:str(mean(Q(t[i][k]) for t in trios))
                                     for k in trios[0][0]} for i in AGES]
        results["reset" if reset else "history"] = dict(judges=totals,paths=rows,means=means)
    return dict(plan=digest(f.read(f.HERE/"SUCCESSORS.md")),input_digest=digest(wire(read)),**results)


if __name__=="__main__":
    import audit_successors
    obj = analysis(json.loads(f.read(op.DONE)),json.loads(f.read(f.HERE/"operator_readout.json")),
                   audit_successors)
    save(f.HERE/"successors.json",obj)
    print("independently checked",len(obj["history"]["judges"]), "judges under both histories")
