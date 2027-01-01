"""Terminal scoring, retaining action frequencies as well as losses.

Each function consumes one manuscript. Units for losses and excess costs
are integer millionths. Counts and frequencies are kept separate.
"""
import editions as e
from editions import need


SCORE = ("C","D","A","J","E","F","P","M","N","U","H","V")
CROSSED = ("J35","J53")
FIXED = ("basic","rich","position","pooled","persistence","average","fast","slow","local")
COMMON = ("keep","install","back","prefix","oracle")
ACTIONS = ("keep","install","return")
EVENTS = ("harm_install","miss_install","harm_return","miss_return","wrong_keep")
DIRECTIONS = ("better_install","worse_install","better_return","worse_return")
COUNTS = (*ACTIONS,"offered_install","offered_return",*DIRECTIONS,*EVENTS,"regret",
          *("cost_"+name for name in EVENTS))
REVIEW = tuple(k+"_"+name for k in ("J","E") for name in COUNTS)
FIELDS = ("n",*SCORE,*CROSSED,*FIXED,*COMMON,*REVIEW)


def loss(p, changed):
    need(e.integer(p,10,990) and e.integer(changed,0,1))
    return (p-1000*changed)**2


def terminal(step):
    positions,actor,memory,choice,options = step
    need(len(positions) == len(options) == 3 and e.integer(choice,0,2))
    need(options[0] and options[choice])
    need(all((i is None) == (p is None) for i,p in zip(positions,options,strict=True)))
    need(all(z is None or (len(z) == 1 and e.integer(z[0],10,990)) for z in options))
    return choice,tuple(z[0] if z is not None else None for z in options)


def action(step, changed):
    pick,probs = terminal(step)
    costs = {j:loss(v,changed) for j,v in enumerate(probs) if v is not None}
    best = min(costs.values())
    facts = {name:int(j == pick) for j,name in enumerate(ACTIONS)}
    facts["regret"] = costs[pick]-best
    for j,name in enumerate(ACTIONS[1:],1):
        delta = costs[0]-costs.get(j,costs[0])
        facts.update({
            "offered_"+name:int(j in costs),
            "better_"+name:int(delta >= 1000),
            "worse_"+name:int(delta <= -1000),
            "harm_"+name:int(pick == j and delta <= -1000),
            "miss_"+name:int(pick == 0 and delta >= 1000),
        })
        facts["cost_harm_"+name] = -delta*facts["harm_"+name]
        facts["cost_miss_"+name] = delta*facts["miss_"+name]
    facts["wrong_keep"] = int(pick == 0 and costs[0]-best >= 1000)
    facts["cost_wrong_keep"] = facts["wrong_keep"]*facts["regret"]
    need(set(facts) == set(COUNTS))
    return costs[pick],facts


def baseline(row, changed):
    fixed = row["fixed"]
    shared = row["comparison"]
    need(set(fixed) == set(FIXED) and set(shared) == set(COMMON)-{"oracle"})
    estimates = {**fixed,**shared}
    costs = {name:loss(p,changed) for name,p in estimates.items()}
    costs["oracle"] = min(costs[k] for k in ("keep","install","back"))
    return dict(n=1,**costs)


def one(key, record, changed, comparator):
    need(set(record) == {"forecasts","traces"})
    special = key.endswith("-paired-5")
    expected = set(SCORE)-{"A"}
    if special:
        expected.update(CROSSED)
    preds = record["forecasts"]
    traces = record["traces"]
    need(set(preds) == expected and set(traces) == expected-{"C","D"})
    numbers = {name:loss(prob,changed) for name,prob in preds.items()}
    numbers.update(n=1,A=numbers["C"]-numbers["D"])
    for which,steps in traces.items():
        need(len(steps) == 4)
        chosen,options = terminal(steps[-1])
        need(options[chosen] == preds[which])
        if which in {"J","H","M","J35","J53"}:
            need(options[0] == comparator["keep"] and options[1] == comparator["install"])
            need((options[2] or options[0]) == comparator["back"])
        if which in {"E","J"}:
            cost,statistics = action(steps[-1],changed)
            need(cost == numbers[which])
            numbers.update({which+"_"+m:n for m,n in statistics.items()})
    need(numbers["V"] == numbers["F"])
    if key.endswith("-1"):
        need(numbers["E"] == numbers["D"] and numbers["J"] == numbers["H"])
    return numbers


def frame(row,changed):
    ref = baseline(row,changed)
    results = {"fixed":ref}
    programs = row["programs"]
    for name,record in programs.items():
        values = one(name,record,changed,row["comparison"])
        need(values["J"]-ref["oracle"] == values["J_regret"])
        results[name] = values
    return results
