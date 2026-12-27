"""Post hoc first-event schedule audit and externally initialized comparison."""
from collections import Counter
from dataclasses import replace
from fractions import Fraction as Q
from itertools import permutations
import json

from reader import BASE, digest, require, save, wire
import exposure
import replacement as m
import revision as r
from learning import State

MODES = ("self","rotated","fixed","joint","accept","refuse")


def first_events(table):
    require(len(table)==5 and all(len(level)==7 for level in table),"seven episode design")
    individual = [Counter() for _ in range(3)]
    silent = 0
    for order in permutations(range(7),5):
        all_refused = True
        for p in range(3):
            actions = [table[g][e][p] for g,e in enumerate(order)]
            active = any(a in ("A","W") for a in actions)
            individual[p]["entered"] += active
            individual[p]["installed"] += "A" in actions
            if "A" in actions:
                individual[p]["first_"+str(1+actions.index("A"))] += 1
            all_refused &= not active
        silent += all_refused
    return dict(prefixes=2520,silent=silent,sequences=list(map(dict,individual)))


def forced_first(policy,w):
    gate = State(policy).begin(tuple(v[:2] if v else None for v in w)+(None,))
    vote = gate.trial(tuple(v[2] if v else None for v in w)+(None,))
    yes = tuple(True if v else None for v in w)+(None,)
    vote = replace(vote,entry=replace(gate,admit=yes),forced=yes,
                   actions=tuple("A" if x else None for x in yes))
    return vote.finish(tuple(v[3] if v else None for v in w)+(None,))


def costs(lines):
    known = [x for x in lines if x["action"]]
    refusals = [x for x in known if x["action"]=="R"]
    missed = [x for x in refusals if x["refused_profitable"]]
    def trial(x):
        b,c = map(Q,x["signals"][2:])
        return (b+x["forced"]*c)/2
    return dict(actions=dict(Counter(r["action"] or "missing" for r in lines)),
                missed=len(missed),forced_loss=str(sum(map(trial,missed),Q())),
                oracle_missed=sum(Q(x["costs"][0])>0 for x in refusals),
                oracle_loss=str(sum((Q(x["costs"][0]) for x in refusals),Q())),
                avoided=str(sum((-min(trial(x),0) for x in refusals),Q())),
                tied=sum(trial(x)==0 for x in refusals))


def initialized(policy,branch,programs,score):
    history,rows = (),[]
    labels = ["zero"]*3
    state = None
    counter = Counter()
    for g in range(1,6):
        slots = [r.key(g,i,branch) for i in m.POSITIONS]
        rules = [programs[label] for label in labels]
        bases = [score(label,g-1) for label in labels]
        w = [None if programs[k] is None else tuple(a-b for a,b in
             zip(score(k,g-1),bases[p],strict=True)) for p,k in enumerate(slots)]
        if g==1:
            observed = [None if not v else exposure.Outcome(sum(v[:2])>0,True,True,*v[2:]) for v in w]
            donors = {p:p for p,v in enumerate(w) if v}
            history = tuple(x for x in observed if x)
            if policy not in ("self","rotated"):
                state = forced_first(policy,w)
        else:
            observed,history,state,donors = m.choices(policy,w,rules,history,state)
        for p,x in enumerate(observed):
            row = m.line(g,p,labels[p],slots[p],bases[p],w[p],x,donors.get(p))
            if g>1 and x:
                fixed = exposure.Outcome(x.early,x.early,sum(w[p][:3])>0,x.b,x.c)
                row.update(fixed=fixed.action,fixed_gain=str(fixed.gain))
                if fixed.action!=x.action:
                    key = "entry" if fixed.tried!=x.tried else "withdrawal"
                    counter[key] += 1
                    counter[key+"_payoff"] += fixed.gain!=x.gain
            rows.append(row)
        labels = [x["next_rule"] for x in rows[-3:]]
    extra = [[sum(score(k,e))/4 for k in labels] for e in (5,6)]
    return dict(rows=rows,after_first=costs(rows[3:]),against_fixed=dict(counter),
                mean=str(sum(Q(x["absolute"]) for x in rows)/15),
                terminal=str(sum(map(sum,extra))/6),extra=[list(map(str,v)) for v in extra])


def analyze(report,episodes,original):
    require(len(episodes)==7,"expected original seven episodes")
    programs = {k:x["program"] for k,x in report["slots"].items()}
    programs["zero"] = r.ZERO
    cache = {}
    def score(label,e):
        k = label,e
        if k not in cache:
            cache[k] = m.returns(programs[label],episodes[e])
        return cache[k]
    def base_action(label,e):
        if programs[label] is None:
            return None
        x,y,b,c = [v-u for v,u in zip(score(label,e),score("zero",e),strict=True)]
        return "R" if x+y<=0 else "W" if x+y+b<=0 else "A"
    out = {}
    for branch in r.BRANCH:
        table = [[[base_action(r.key(g,p,branch),e) for p in range(3)] for e in range(7)]
                 for g in range(1,6)]
        factual = original["branches"][branch]["self"]["rows"]
        require([x["action"] for x in factual]==sum((table[g][g] for g in range(5)),[])==["R"]*15,
                "all refusal check")
        alt = {mode:initialized(mode,branch,programs,score) for mode in MODES}
        require(alt["accept"]["mean"]==original["branches"][branch]["accept"]["summary"]["absolute"],
                "always retain control")
        out[branch] = dict(schedule=first_events(table),factual=costs(factual),initialized=alt)
    return out


if __name__=="__main__":
    def read(file):
        return json.loads((BASE/file).read_bytes())
    raw = read("transfer_offers.json")
    result = read("replacement.json")
    proposed = read("revisions.json")
    transfer = read("transfer_results.json")
    design = read("transfer_design.json")
    require(digest(wire(raw))==design["offer_digest"] and digest(wire(design))==transfer["design"]
            and digest(wire(proposed))==transfer["policies"] and digest(wire(transfer))==result["transfer"],
            "changed records")
    waves = tuple(tuple(tuple(tuple(map(Q,row)) for row in w) for w in group) for group in raw)
    data = analyze(proposed,waves,result)
    save(BASE/"bootstrap.json",dict(branches=data,replacement=digest(wire(result))))
    for k,v in data.items():
        print(k,v["schedule"],v["factual"])
        for name,row in v["initialized"].items():
            print(name,row["after_first"]["actions"],row["against_fixed"],
                  round(float(Q(row["mean"])),5),round(float(Q(row["terminal"])),5))
