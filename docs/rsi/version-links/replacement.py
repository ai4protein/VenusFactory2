"""Incumbent correction programs judge their replacements on new evidence."""
from collections import Counter
from fractions import Fraction as Q
import json

import exposure
import revision
import transfer
from reader import BASE, PRIVATE, digest, require, save, wire
from learning import State

POLICIES = ("self","rotated","fixed","joint","accept","withdraw","refuse",
            "shadow_fixed","shadow_joint")
POSITIONS = range(3)


def returns(program, episode):
    """Paired calibration returns on new journals after a common first wave."""
    choices,_ = transfer.revised(program,episode,False)
    return tuple(sum(x.gain for x in choices[i:i+4])/4 for i in (4,8,12,16))


def decision(trees, history, signals, b):
    entered, forced = [],[]
    for rule,pair,value in zip(trees,signals,b,strict=True):
        entered.append(exposure.admissions(rule,history,(pair,))[0])
        forced.append(exposure.continuation(rule,history,(pair,),(value,))[0])
    return entered,forced


def choices(mode,w,trees,history,state):
    signals = tuple(t[:2] if t else None for t in w)
    trial = tuple(t[2] if t else None for t in w)
    terminal = tuple(t[3] if t else None for t in w)
    if state:
        start = state.begin(signals+(None,))
        vote = start.trial(trial+(None,))
        admitted,forced = start.admit[:3],vote.forced[:3]
        next_state = vote.finish(terminal+(None,))
    else:
        admitted,forced = decision(trees,history,signals,trial)
        next_state = None
    active = [i for i in POSITIONS if w[i]]
    donors = active[1:]+active[:1] if mode=="rotated" else active
    ids = dict(zip(active,donors,strict=True))
    if mode=="rotated":
        rotated = tuple(trial[ids[i]] if i in ids else None for i in POSITIONS)
        _,learned = decision(trees,history,signals,rotated)
    else:
        learned = forced
    actual,updates = [],[]
    for i in POSITIONS:
        if i in ids:
            early = sum(signals[i])>0
            actual.append(exposure.Outcome(early,admitted[i],forced[i],*w[i][2:]))
            updates.append(exposure.Outcome(early,admitted[i],learned[i],*w[ids[i]][2:]))
        else:
            actual.append(None)
    return actual,history+tuple(updates),next_state,ids


def line(g,p,label,slot,base,diff,obs,donor):
    continuation = obs.continuation if obs else None
    before = (base[2]+base[3])/2
    gain = obs.gain if obs else Q()
    row = dict(g=g,p=p,incumbent=label,slot=slot,action=obs.action if obs else None,
               forced=continuation,next_rule=slot if obs and obs.action=="A" else label,
               signals=list(map(str,diff)) if diff else None,gain=str(gain),absolute=str(before+gain),
               costs=list(map(str,obs.costs(True))) if obs else None,donor=donor,
               refused_profitable=bool(obs and not obs.tried and obs.target>0),
               retained_harm=bool(obs and obs.action=="A" and obs.c<0))
    if diff:
        row["alternatives"] = ["0",str(obs.b/2),str((obs.b+obs.c)/2)]
    return row


def path(policy,branch,programs,episodes,cache,common):
    shadow = policy.startswith("shadow_")
    mode = policy.removeprefix("shadow_")
    state = None if mode in ("self","rotated") else State(mode)
    rows,history = [],()
    labels = ["zero"]*3

    def score(name,number):
        key = (name,number)
        if key not in cache:
            cache[key] = returns(programs[name],episodes[number-1])
        return cache[key]

    for g in range(1,6):
        if shadow:
            labels = [r["incumbent"] for r in common[3*g-3:3*g]]
        slots = [revision.key(g,p,branch) for p in POSITIONS]
        rules = [programs[x] for x in labels]
        start = [score(x,g) for x in labels]
        offers = []
        for p,s in enumerate(slots):
            offers.append(None if programs[s] is None else tuple(
                v-u for v,u in zip(score(s,g),start[p],strict=True)))
        outcome,history,state,donors = choices(mode,offers,rules,history,state)
        for p in POSITIONS:
            rows.append(line(g,p,labels[p],slots[p],start[p],offers[p],outcome[p],donors.get(p)))
        labels = [r["next_rule"] for r in rows[-3:]]
    extra = None if shadow else [[str(sum(score(k,g))/4) for k in labels] for g in range(6,len(episodes)+1)]
    total = {k:str(sum(Q(x[k]) for x in rows)/15) for k in ("gain","absolute")}
    regret = sum((Q(v) for x in rows if x["costs"] for v in x["costs"]),Q())
    total.update(regret=str(regret),counts=dict(Counter(x["action"] or "missing" for x in rows)))
    return dict(rows=rows,summary=total,final=None if shadow else labels,extra=extra)


def matched(first,second):
    out = dict(entry=0,entry_payoff=0,keep=0,keep_payoff=0)
    delta = Q()
    for a,b in zip(first,second,strict=True):
        require(all(a[k]==b[k] for k in ("incumbent","slot","signals")),"different offers")
        if a["action"]!=b["action"]:
            stage = "entry" if "R" in (a["action"],b["action"]) else "keep"
            out[stage] += 1
            out[stage+"_payoff"] += a["gain"]!=b["gain"]
            delta += Q(a["gain"])-Q(b["gain"])
    return dict(out,advantage=str(delta/15))


def evaluate(revisions,episodes):
    if len(episodes)<5:
        return dict(insufficient=True,branches={})
    programs = {s:x["program"] for s,x in revisions["slots"].items()}
    programs["zero"] = revision.ZERO
    branches,cache,comparisons = {},{},{}
    for k in revision.BRANCH:
        paths = branches[k] = {}
        for policy in POLICIES:
            paths[policy] = path(policy,k,programs,episodes,cache,paths.get("self",{}).get("rows"))
        comparisons[k] = {control:matched(paths["self"]["rows"],paths["shadow_"+control]["rows"])
                          for control in ("fixed","joint")}
    return dict(insufficient=False,branches=branches,comparisons=comparisons)


def main():
    import check_replacement
    meta = json.loads((BASE/"transfer_design.json").read_bytes())
    data = json.loads(((BASE if meta["published"] else PRIVATE)/"transfer_offers.json").read_bytes())
    completed = json.loads((BASE/"transfer_results.json").read_bytes())
    report = json.loads((BASE/"revisions.json").read_bytes())
    require(completed["policies"]==digest(wire(report)) and completed["design"]==digest(wire(meta))
            and digest(wire(data))==meta["offer_digest"],"changed transfer")
    episodes = tuple(tuple(tuple(tuple(map(Q,row)) for row in w) for w in group) for group in data)
    result = evaluate(report,episodes)
    check_replacement.verify(report,episodes,result)
    result["transfer"] = digest(wire(completed))
    save(BASE/"replacement.json",result)
    print("Episodes",len(episodes),"insufficient",result["insufficient"])
    print(result.get("comparisons",{}))


if __name__=="__main__":
    main()
