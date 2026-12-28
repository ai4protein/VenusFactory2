"""Replay a frozen decision panel. No agent receives this module's output."""
from functools import lru_cache
import json
import sys

from contrast import compare
from diagnostics import describe
from rounds import (HERE, ACTIONS, ARMS, METRICS, START, Stack, Program, act, average,
                    blend, hits, load, measures, need, pack, save, sha, values)
from evolve import verify


def diagnostic(ch,y):
    as_list = lambda pair: None if pair is None else list(pair)
    return dict(action=ch.action,current=as_list(ch.current),proposal=as_list(ch.proposal),
                previous=as_list(ch.previous),truth=y)


def evaluate(program,panel):
    journals, scores, choices, traces = [], [], [], []
    for journal in panel:
        details, metrics, executed, plans = [], [], [], []
        for task in journal:
            y = task[-1][1]
            ch = act(program,task,audit=True)
            returns = values(ch,y)
            details.append(diagnostic(ch,y))
            metrics.append(measures(ch.action,returns))
            executed.append(tuple(sorted(ch.pair())))
            plans.append([ch.action,list(ch.weights),list(returns),list(ch.pair())])
        journals.append(details)
        scores.append([average(v) for v in zip(*metrics,strict=True)])
        choices.extend(executed)
        traces.append(plans)
    diagnostics = describe(journals)
    means = dict(zip(METRICS,[average(v) for v in zip(*scores,strict=True)],strict=True))
    need(float(means["yield"])==diagnostics["means"]["selected_hits"])
    need(float(means["regret"])==diagnostics["means"]["regret"])
    return dict(utility=[s[0] for s in scores],means=means,choices=choices,
                actions=[row[0] for journal in traces for row in journal],
                diagnostics=diagnostics,trace=traces)


def bars(panel):
    names = ("word","bigram","character","logistic","equal","current")
    def score(task):
        (first,y),_,(target,z) = task
        active = 2 if hits(first[2],y)>hits(first[0],y) else 0
        return [hits(pair,z) for pair in (*target,blend(target,[1]*4),target[active])]
    rows = [[average(v) for v in zip(*map(score,journal),strict=True)] for journal in panel]
    return dict(zip(names,[float(average(v)) for v in zip(*rows,strict=True)],strict=True))


def mistaken(choice,truth):
    metrics = measures(choice.action,values(choice,truth))
    return metrics[1+ACTIONS.index(choice.action)]>0


def coverage(path,order,development,delivered=False):
    support = {a:[] for a in ACTIONS}
    for g,indices in enumerate(order):
        if delivered and path["decisions"][g]["status"]!="valid":
            continue
        actor = Program(path["programs"][g])
        for j in indices:
            types = set()
            for task in development[j]:
                ch = act(actor,task)
                if mistaken(ch,task[-1][1]):
                    types.add(ch.action)
            for a in types:
                support[a].append(j)
    need(all(len(v)==len(set(v)) for v in support.values()))
    return {k:len(v) for k,v in support.items()}


def audit_line(line,score):
    actor = Stack()
    results = []
    for g,event in enumerate(line["decisions"]):
        rule = event["rule"]
        need(actor.current.export()==line["programs"][g])
        if not rule:
            results.append(dict(status=event["status"]))
            continue
        proposal = Program(rule["program"])
        next_state = actor.revise(rule["move"],proposal)
        options = dict(keep=actor.current,install=proposal,restore=actor.previous)
        options = {k:v for k,v in options.items() if v is not None}
        utilities = {k:score(p)["means"]["yield"] for k,p in options.items()}
        chosen = utilities[rule["move"]]
        key = rule["prediction"]
        delta = score(proposal)["means"][key] - score(actor.current)["means"][key]
        if key!="yield":
            delta = -delta
        old = score(actor.current)["choices"]
        count = lambda p:sum(a!=b for a,b in zip(old,score(p)["choices"],strict=True))
        old_actions = score(actor.current)["actions"]
        new_actions = score(next_state.current)["actions"]
        results.append(dict(move=rule["move"],prediction=key,predicted_gain=float(delta),
                            distinct_proposal=proposal!=actor.current,
                            changed_actions=sum(a!=b for a,b in zip(old_actions,new_actions,strict=True)),
                            prediction_met=delta>0,changed_pairs=count(next_state.current),
                            proposed_changes=count(proposal),
                            options={k:float(v) for k,v in utilities.items()},
                            change=float(chosen-utilities["keep"]),
                            lost_to_best=float(max(utilities.values())-chosen),
                            mistaken=(chosen<utilities["keep"] if rule["move"]!="keep"
                                      else chosen<max(utilities.values()))))
        actor = next_state
    need(actor.current.export()==line["programs"][-1])
    return results


def planned(paths,leader):
    suites = {name:[] for name in ("reassigned","uninformed","supervised","acceleration")}
    for i in range(3):
        start,_,middle,_,end = paths[i,"linked"]
        for name,rows in suites.items():
            if name=="acceleration":
                rows.append([float((e-2*m+s)/2) for e,m,s in zip(end,middle,start,strict=True)])
            else:
                ref = leader if name=="supervised" else paths[i,name][-1]
                rows.append([float(e-v) for e,v in zip(end,ref,strict=True)])
    return compare(suites)


def assess(frozen,development,panel):
    @lru_cache(None)
    def score(program):
        return evaluate(program,panel)

    controls = frozen["controls"]
    refs = bars(panel)
    fixed = refs[("word","bigram","character","logistic")[controls["ranker"]]]
    leaders = [score(Program(lead["program"])) for lead in controls["leaders"]]
    paths, details, all_moves, programs = {}, [], set(), {}
    def register(p):
        key = sha(pack(p.export()))
        if key not in programs:
            row = score(p)
            programs[key] = dict(policy=p.export(),trace=row["trace"],diagnostics=row["diagnostics"])
        return key

    for line in frozen["lines"]:
        i,arm = line["line"],line["arm"]
        versions = list(map(Program,line["programs"]))
        paths[i,arm] = [score(p)["utility"] for p in versions]
        metrics = [{k:float(v) for k,v in score(p)["means"].items()} for p in versions]
        end = versions[-1].export()
        crosses = {k:Program(START.export()|{k:v}) for k,v in end.items()}
        changes = audit_line(line,score)
        if arm=="linked":
            all_moves.update(r["move"] for r in changes if "move" in r and
                             (r["move"]!="keep" or r["distinct_proposal"]))
        for choice in line["decisions"]:
            if choice["rule"]:
                register(Program(choice["rule"]["program"]))
        details.append(dict(line=i,arm=arm,metrics=metrics,changes=changes,
                            coverage=coverage(line,controls["waves"],development),
                            delivered=coverage(line,controls["waves"],development,True),
                            policies=[register(p) for p in versions],
                            crossed={k:float(score(p)["means"]["yield"]) for k,p in crosses.items()}))
    effects = planned(paths,leaders[-1]["utility"])
    trajectory = {a:[float(average([average(paths[i,a][g]) for i in range(3)]))
                     for g in range(5)] for a in ARMS}
    steps = [b-a for a,b in zip(trajectory["linked"],trajectory["linked"][1:])]
    gain = average([average(paths[i,"linked"][-1])-average(paths[i,"linked"][0])
                    for i in range(3)])
    conditions = dict(positive_intervals=all(e["lower"]>0 for e in effects.values()),
                      minimum_gain=gain*50>=1,at_least_fixed=trajectory["linked"][-1]>=fixed,
                      all_lines=all(average(paths[i,"linked"][-1])>average(paths[i,"linked"][0])
                                    for i in range(3)),
                      exposure=all(min(d["coverage"].values())>=8
                                   for d in details if d["arm"]=="linked"),
                      delivered=all(min(d["delivered"].values())>=8
                                    for d in details if d["arm"]=="linked"),
                      program_moves=all_moves=={"install","keep","restore"})
    return dict(lines=details,contrasts=effects,trajectory=trajectory,steps=steps,
                references=refs,supervised=[float(p["means"]["yield"]) for p in leaders],
                selected_fixed=fixed,criteria=conditions,passed=all(conditions.values())), programs


def main(create):
    lock = json.loads((HERE/"frozen.lock").read_bytes())
    dev = lock["panel"]
    frozen = verify(dev,lock)
    intake = {}
    for part in ("development","calibration"):
        records = list(map(json.loads,(HERE/(part+".jsonl")).read_bytes().splitlines()))
        item = records[-1]
        need(item["stage"]=="complete" and item["part"]==part)
        intake[part]=item["sha256"]
        if part=="calibration":
            need([x for x in records if x.get("stage")=="open"][-1]["pins"][1:] ==
                 [dev,sha((HERE/"frozen.lock").read_bytes())])
    need(intake["development"]==dev)
    results,programs = assess(frozen,load("development",dev),load("calibration",intake["calibration"]))
    for name,item in (("results.json",results),("decisions.json",programs)):
        path = HERE/name
        if create:
            save(path,item)
        need(path.read_bytes()==pack(item))
        print(name,len(pack(item)),sha(pack(item)))
    print(results["trajectory"])
    print(results["criteria"])


if __name__ == "__main__":
    need(sys.argv[1:] in ([],["--create"]))
    main(bool(sys.argv[1:]))
