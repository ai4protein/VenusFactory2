"""Score submitted and retained procedures on the common development readout."""
from collections import Counter
from fractions import Fraction as Q
import json

import operator_pilot as op
import operator_rules as core
import refit as f
from refit import mean, require
from requests_numeric import digest, wire
from reader import save

MODES = ("submitted","installed")
EPOCHS = (0,1,3,5)
METRICS = ("forced","audit","gain","absolute","opportunity")
CONTROL = dict(unchanged=0, weak="light", main="step", strong="strong")


def summary(program,bank):
    trace = core.play(program,bank)
    results = {}
    for model in core.MODELS:
        totals = Counter()
        grouped = []
        for step in trace["steps"][model]:
            c = Q(step["audit"])
            gain = Q(step["gain"])
            potential = []
            for early, admitted, retained, b, final in step["votes"]:
                b, final = Q(b), Q(final)
                action = "R" if not admitted else "A" if retained else "W"
                totals[action] += 1
                totals["missed"] += not admitted and b+retained*final>0
                totals["harmful_trial"] += admitted and b+retained*final<0
                totals["premature"] += action=="W" and final>0
                totals["harmful_keep"] += action=="A" and final<0
                potential.append(max(Q(),b,b+final)/2)
            require(gain<=mean(potential),"impossible payoff")
            grouped.append((Q(step["start_audit"])+c,c,gain,Q(step["baseline"])+gain,mean(potential)))
        require(len(grouped)==10 and sum(totals[k] for k in "RWA")==30,"readout")
        results[model] = dict(values={k:str(mean(col)) for k,col in
                                      zip(METRICS,zip(*grouped,strict=True),strict=True)},
                              actions=dict(totals),groups=[list(map(str,x)) for x in grouped])
    return results


def measurements(values):
    out = {}
    for model in core.MODELS:
        get = lambda condition,k:Q(values[condition][model]["values"][k])
        row = {k:get("full",k) for k in METRICS}
        for metric in ("gain","audit"):
            row[metric+"_empty"] = get("full",metric)-get("empty",metric)
            for shift in ("next","previous"):
                row[metric+"_"+shift] = get("self",metric)-get(shift,metric)
        out[model] = {k:str(v) for k,v in row.items()}
    return out


def inventory(report):
    trees = {}
    def remember(program):
        key = digest(wire(program))
        require(trees.setdefault(key,program)==program,"proposal collision")
        return key
    controls = {key:remember(dict(core.START,update=k)) for key,k in CONTROL.items()}
    chains = {}
    for name,path in report["paths"].items():
        programs = {k:[controls["main"]] for k in MODES}
        for r in path:
            submitted = report["slots"][r["slot"]]["program"]
            programs["installed"].append(remember(r["installed"]))
            programs["submitted"].append(remember(r["incumbent"] if submitted is None else submitted))
        require(all(len(path)==6 for path in programs.values()), "truncated sequence")
        chains[name] = programs
    require(set(chains)=={f"{p}-{arm}" for p,arm in op.PATHS},"scheduled paths")
    return trees,controls,chains,remember


def path_estimates(paths,stats):
    def average(keys):
        return {k:str(mean(Q(stats[key][model][k]) for key in keys)) for k in stats[keys[0]][model]}

    results = {}
    for mode in MODES:
        results[mode] = {}
        for model in core.MODELS:
            by_arm = {}
            for arm in op.ARMS:
                by_arm[arm] = [average([paths[f"{p}-{arm}"][mode][g] for p in op.SEQS])
                               for g in range(6)]
            changes = []
            keys = [k for k in by_arm["linked"][0] if k!="opportunity"]
            for left,right in ((1,3),(3,5)):
                delta = {k:Q(by_arm["linked"][right][k])-Q(by_arm["linked"][left][k]) for k in keys}
                changes.append(dict(start=left,end=right,delta={k:str(x) for k,x in delta.items()},
                                    failed=[k for k,x in delta.items() if x<=0]))
            advantage = {}
            for arm in ("masked","reassigned"):
                advantage[arm] = {str(g):{k:str(Q(by_arm["linked"][g][k])-Q(by_arm[arm][g][k]))
                             for k in keys} for g in (1,3,5)}
            results[mode][model] = dict(series=by_arm,steps=changes,writing=advantage)
    return results


def ballot(report):
    rows, previous, classes, votes = [], set(), Counter(), Counter()
    for name,path in report["paths"].items():
        switched = False
        for i,r in enumerate(path):
            active = switched
            changed = r["incumbent"]!=r["installed"]
            switched |= changed
            key = r["slot"]
            if key in previous:
                require(i==0 and not active,"unexpected duplicate")
                continue
            previous.add(key)
            item = dict(slot=key,after=active,changed=changed,action=r["action"])
            votes[r["action"]] += 1
            if r["offers"] is not None:
                x,y,b,c = map(Q,r["offers"])
                best = max(Q(),b,b+c)/2
                item.update(potential=str(best),b=str(b),c=str(c),paid=r["gain"])
                require(best>=Q(item["paid"]),"regret")
                if active:
                    classes["decisions"] += 1
                    classes["potential"] += best>0
                    classes["trial_positive"] += b>0
                    classes["trial_negative"] += b<0
                    classes["audit_positive"] += c>0
                    classes["audit_negative"] += c<0
                    classes["new_installations"] += changed
            rows.append(item)
    require(previous==set(report["slots"]), "missing delivery")
    prompts = {}
    for g in range(2,6):
        prompts[g] = sum(report["slots"][op.slot(g,p,"linked")]["prompt_sha256"]==
                         report["slots"][op.slot(g,p,"reassigned")]["prompt_sha256"]
                         for p in op.SEQS)
    return dict(records=rows,after=dict(classes),actions=dict(votes),
                identical_prompts={str(g):v for g,v in prompts.items()})


def transfer(report):
    require(not report["stopped"],"partial campaign")
    trees, controls, paths, remember = inventory(report)
    values = {key:{} for key in trees}
    for condition in core.CHECKS:
        bank = core.build(range(40,50),condition)
        for key,tree in trees.items():
            values[key][condition] = summary(tree,bank)
    stats = {k:measurements(x) for k,x in values.items()}
    estimates = path_estimates(paths,stats)
    crosses = {}
    full = core.build(range(40,50))
    extra = {}
    for p in op.SEQS:
        chain = paths[f"{p}-linked"]["installed"]
        cells = {}
        for source in EPOCHS:
            for judge in EPOCHS:
                rule = dict(update=trees[chain[source]]["update"],
                            **core.permits(trees[chain[judge]]))
                key = remember(rule)
                if key not in values and key not in extra:
                    extra[key] = summary(rule,full)
                cells[f"{source}-{judge}"] = key
                if source==judge:
                    require(key==chain[source], "identity crossover")
        crosses[str(p)] = cells
    return dict(source=digest(wire(report)),metrics=list(METRICS),controls=controls,paths=paths,
                trees=trees,values=values,stats=stats,contrasts=estimates,crosses=crosses,
                hybrids=extra,opportunities=ballot(report))


if __name__=="__main__":
    obj = transfer(json.loads(f.read(op.DONE)))
    save(f.HERE/"operator_readout.json",obj)
    print("programs",len(obj["values"]),"additional hybrids",len(obj["hybrids"]))
    print(obj["opportunities"]["actions"],obj["opportunities"]["after"])
