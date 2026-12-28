"""Prequential tests on new waves. No fourth-generation prospective development score."""
from functools import lru_cache
import json
import sys

from author import Stack, PREDICTIONS
from panels import (ARMS, HERE, START, RIDGE, Updater, evaluate, load, mean, need,
                    pack, paired, save, sha, summary)
from screen import comparator

PRESENCE = Updater(dict(credit=1,score="m"))
BASELINES = ("word","local","offer","mixture")
SCALE = 10000


def averages(scores):
    return [mean(t[4] for t in group) for group in scores]


def diff(left,right):
    return [a-b for a,b in zip(left,right,strict=True)]


def measure(rule,wave):
    (real,reassigned),(target,_) = wave
    warm = evaluate(rule,real,target,check=True)
    wrong = evaluate(rule,reassigned,target,check=True)
    cold = evaluate(rule,[],target,mode="cold")
    original = evaluate(rule,[],target,mode="parent")
    performance = averages(warm)
    def change(rows):
        return [sum(u[3]!=v[3] for u,v in zip(a,b,strict=True))
                for a,b in zip(rows,warm,strict=True)]
    return dict(loss=performance,A=diff(averages(original),performance),
                F=diff(averages(wrong),performance),C=diff(averages(cold),performance),
                action=change(original),content=change(wrong),presence=change(cold),
                report=summary(warm,raw=True))


def static(panel,g):
    past = [row for wave in panel["waves"][:g] for row in wave]
    current = panel["waves"][g]
    target = current[len(current)//2:]
    leaders = []
    all_scores = []
    for k in range(2):
        history = [comparator(row,panel["prior"],k) for row in past]
        means = list(map(mean,zip(*history,strict=True)))
        leaders.append(means.index(min(means)))
        all_scores.append([comparator(row,panel["prior"],k) for row in target])
    selected = [mean(all_scores[k][j][leaders[k]] for k in range(2)) for j in range(len(target))]
    constants = {name:mean(row[i] for group in all_scores for row in group)
                 for i,name in enumerate(BASELINES)}
    return dict(indices=leaders,loss=selected,alternatives=constants)


def combine(results,field):
    return list(map(mean,zip(*(v[field] for v in results),strict=True)))


def rounded(v):
    return round(v,10)


def summarize(results):
    scores = {k:rounded(SCALE*mean(combine(results,k))) for k in ("loss","A","F","C")}
    counts = [sum(sum(x[k]) for x in results) for k in ("action","content","presence")]
    return dict(scores,changes=counts,errors=[
        rounded(mean(x["report"][i] for x in results)) for i in (1,2,3,4)],
        taken=[sum(x["report"][i] for x in results) for i in (5,6,7)])


def table(v):
    return {name:[summarize([p[k] for p in lines]) for k in range(len(lines[0]))]
            for name,lines in v.items()}


def review(before,event,measure_rule):
    submission = event["rule"]
    if submission is None:
        return dict(state=event["status"])
    options = before.options(submission)
    values = {k:measure_rule(p)["report"][:5] for k,p in options.items() if p}
    winner = {"keep":"incumbent","install":"offer","restore":"older"}[submission["move"]]
    predicted = PREDICTIONS.index(submission["prediction"])
    best = min(v[0] for v in values.values())
    was = values["incumbent"][0]
    now = values[winner][0]
    harm = was-best if winner=="incumbent" else max(0.0,now-was)
    return dict(state="valid",move=submission["move"],alternatives=values,harm=harm,
                regret=now-best,forecast=submission["prediction"],
                met=values["offer"][predicted]<values["incumbent"][predicted])


def comparison(by_arm,control_loss,numeric,complete):
    def outcome(arm,k,field):
        return mean(combine([line[k] for line in by_arm[arm]],field))
    def change(arm,field):
        return outcome(arm,3,field)-outcome(arm,1,field)
    tests = dict(valid=complete,usage=numeric)
    changes = {}
    for metric in ("A","F"):
        tests[metric+"_positive"] = outcome("matched",3,metric)>1e-12
        gain = change("matched",metric)
        tests[metric+"_increase"] = gain>1e-12
        changes[metric] = {a:rounded(SCALE*change(a,metric)) for a in ARMS}
        for arm in ARMS[1:]:
            tests[metric+"_"+arm] = gain-change(arm,metric)>1e-12
    for key,value in control_loss.items():
        tests["beat_"+key] = outcome("matched",3,"loss")<value-1e-12
    changes["C"] = {a:rounded(SCALE*change(a,"C")) for a in ARMS}
    return dict(gain=changes,tests=tests,advance=all(tests.values()))


def accounting(rows):
    need(len(rows)==36 and len(set(v["case"] for v in rows))==36)
    fields = ("input_tokens","output_tokens","total_tokens","cached_input_tokens","reasoning_output_tokens")
    def costs(records):
        valid = [r["status"]=="valid" for r in records]
        sums = {}
        for f in fields:
            values = [r["usage"][f] for r in records]
            need(all(t is None or (type(t) is int and t>=0) for t in values))
            sums[f] = sum(values) if None not in values else None
        for r in records:
            a,b,c = (r["usage"][f] for f in fields[:3])
            need(None in (a,b,c) or a+b==c)
        return dict(n=len(records),valid=sum(valid),usage=sums,
                    echoes=sum(bool(v["observed_model"]) for v in records),
                    effort_echoes=sum(bool(v["observed_effort"]) for v in records),
                    reconnects=sum(r["reconnections"] for r in records))
    groups = {arm:costs([r for r in rows if "-"+arm+"-" in r["case"]]) for arm in ARMS}
    need(all(v["n"]==12 for v in groups.values()))
    return dict(all=costs(rows),arms=groups)


def assess(panel,programs,rows):
    costs = accounting(rows)
    datasets = paired(panel)
    rounds = []
    for g in range(1,4):
        wave = datasets[g]
        @lru_cache(maxsize=None)
        def measure_rule(rule):
            return measure(rule,wave)
        constant = static(panel,g)
        baselines = {k:measure_rule(v) for k,v in {"start":START,"ridge":RIDGE,"presence":PRESENCE}.items()}
        need(max(map(abs,baselines["presence"]["F"]))<1e-12)
        events = []
        by_arm = {a:[] for a in ARMS}
        for line in programs["lines"]:
            stack = Stack()
            history = [measure_rule(stack.current)]
            for i in range(g):
                event = line["events"][i]
                if i==g-1:
                    item = review(stack,event,measure_rule)
                    events.append(dict(item,line=line["line"],arm=line["arm"]))
                if event["rule"] is not None:
                    stack = stack.revise(event["rule"])
                need(stack.current.export()==line["active"][i+1])
                history.append(measure_rule(stack.current))
            by_arm[line["arm"]].append(history)
        need(all(len(group)==3 for group in by_arm.values()))
        entry = dict(wave=g+1,n=len(wave[1][0]),lines=by_arm,decisions=events,
                     fixed=constant,controls=baselines,tables=table(by_arm))
        if g==3:
            filters = comparison(by_arm,
                {"ridge":mean(baselines["ridge"]["loss"]),"static":mean(constant["loss"])},
                all(costs["all"]["usage"][f] is not None for f in ("input_tokens","output_tokens","total_tokens")),
                costs["all"]["valid"]==36)
        rounds.append(entry)
    return dict(accounting=costs,rounds=rounds,qualification=filters)


if __name__=="__main__":
    import evolve
    need(sys.argv[1:] in (["--write"],["--check"]))
    lock = json.loads((HERE/"frozen.lock").read_bytes())
    programs = evolve.verify(lock["panel"],lock)
    receipts = list(map(json.loads,(HERE/"requests.jsonl").read_bytes().splitlines()))
    out = assess(load(lock["panel"]),programs,receipts)
    path = HERE/"assessment.json"
    if sys.argv[1]=="--write":
        save(path,out)
    need(path.read_bytes()==pack(out))
    print(out["qualification"],sha(pack(out)))
