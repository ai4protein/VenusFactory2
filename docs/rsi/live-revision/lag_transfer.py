"""Contrast the utility of a decision with the score of the combined forecast."""
from fractions import Fraction as Q
import json
import sys

import diagnostics
import gate
import loop
import lag_score
from exposure import Outcome
from reader import digest, require, save, wire

sys.path.insert(0,str(loop.BASE.parent/"supervisor"))
from learning import State

SCORED = tuple(i for i in range(4,20) if i%4>=2)
UNCONDITIONAL = dict(refuse=dict(entry=0,keep=0),withdraw=dict(entry=1,keep=0),
                     accept=dict(entry=1,keep=1))
RULES = dict(initial=gate.START,fixed=gate.FIXED,**UNCONDITIONAL)
STAGES = ("entry","keep")


def avg(seq):
    seq = list(seq)
    return sum(seq,Q())/len(seq)


def episode(windows):
    require(len(windows)==20,"window count")
    batches = [lag_score.offers(s) for s in windows]
    return tuple(tuple(zip(*batches[i:i+4],strict=True)) for i in range(0,20,4))


def joint(opportunities):
    rows = []
    s = State("joint")
    for w in opportunities:
        entry = s.begin(tuple(r[:2] for r in w))
        trial = entry.trial(tuple(r[2] for r in w))
        for i,(x,y,b,c) in enumerate(w):
            r = Outcome(x+y>0,entry.admit[i],trial.forced[i],b,c)
            require(r.action==trial.actions[i],"statistical gate discrepancy")
            rows.append(r)
        s = trial.finish(tuple(r[3] for r in w))
    return tuple(rows)


def masks(outcomes):
    require(len(outcomes)==4,"wave length")
    entry = sum(1<<j for j,h in enumerate(outcomes) if h.tried)
    keep = sum(1<<j for j,h in enumerate(outcomes) if h.action=="A")
    require(keep & entry == keep,"retained refusal")
    return entry,keep


def measure(windows,values):
    require(len(values)==len(SCORED),"score count")
    sizes = [windows[i]["n"] for i in SCORED]
    return dict(value=str(avg(values)),weighted=str(sum(n*v for n,v in
                zip(sizes,values,strict=True))/sum(sizes)))


def score(windows,obs):
    gains = []
    for i in range(4,20,4):
        for offset,mask in enumerate(masks(obs[i:i+4]),2):
            w = windows[i+offset]
            gains.append(lag_score.loss(w,0)-lag_score.loss(w,mask))
    sums = gate.account(obs[4:])
    return dict(**measure(windows,gains),proposal=str(Q(sums["gain"])/16),
                losses=sums,windows=list(map(str,gains)))


def baselines(windows):
    all_controls = [lag_score.controls(windows[i]) for i in SCORED]
    forecasts = {k:measure(windows,[r["q"]-r[k] for r in all_controls]) for k in all_controls[0]}
    ceilings = [lag_score.ceiling(windows[i],windows[i+1]) for i in (6,10,14,18)]
    return dict(forecasts=forecasts,ceiling=str(avg(ceilings)),by_wave=list(map(str,ceilings)),
                denominator=sum(windows[i]["n"] for i in SCORED))


def compare(first,second,full,other):
    """Return first minus second. A keep switch requires a common trial."""
    rows = list(zip(first[4:],second[4:],strict=True))
    found = {}
    for key in STAGES:
        if key=="entry":
            events = [(a,b) for a,b in rows if a.tried!=b.tried]
        else:
            events = [(a,b) for a,b in rows if a.tried and b.tried and a.continuation!=b.continuation]
        found[key] = dict(changes=len(events),help=sum(a.gain>b.gain for a,b in events),
                          harm=sum(a.gain<b.gain for a,b in events),
                          total=str(sum((a.gain-b.gain for a,b in events),Q())))
    require(sum(Q(r["total"]) for r in found.values())==
            16*(Q(full["proposal"])-Q(other["proposal"])),"proposal attribution")
    diffs = [Q(a)-Q(b) for a,b in zip(full["windows"],other["windows"],strict=True)]
    return dict(**found,probability_gain=str(avg(diffs)),
                windows_help=sum(x>0 for x in diffs),windows_harm=sum(x<0 for x in diffs))


def panel(windows,programs):
    out = baselines(windows)
    offers = episode(windows)
    controls = {k:loop.play(rule,offers) for k,rule in RULES.items()}
    controls["joint"] = joint(offers)
    out["gates"] = {k:score(windows,value) for k,value in controls.items()}
    require(Q(out["gates"]["accept"]["value"])==Q(out["forecasts"]["mixture"]["value"])
            and Q(out["gates"]["refuse"]["value"])==0,"benchmark identities")
    out["rules"] = {}
    for key,tree in programs.items():
        rows = {m:diagnostics.experience(tree,offers,m) for m in diagnostics.MODES}
        results = {m:score(windows,v) for m,v in rows.items()}
        comparison = {m:compare(rows["full"],rows[m],results["full"],results[m])
                      for m in diagnostics.MODES[1:]}
        out["rules"][key] = dict(results=results,comparisons=comparison)
        require(all(Q(record["value"])<=Q(out["ceiling"]) for record in results.values()),
                "unattainable forecast")
    require(all(Q(record["value"])<=Q(out["ceiling"]) for record in out["gates"].values()),
            "impossible control score")
    return out


def inventory(report):
    require(not report["stopped"],"incomplete loop")
    trees, paths = {}, {}
    for name,data in report["paths"].items():
        chain = []
        for tree in [gate.START]+[r["installed"] for r in data["path"]]:
            key = digest(wire(tree))
            require(trees.setdefault(key,tree)==tree,"rule fingerprint")
            chain.append(key)
        paths[name] = chain
    require(len(paths)==9 and all(len(c)==6 for c in paths.values()),"missing sequence")
    return trees,paths


def rollout(bank,report):
    trees,paths = inventory(report)
    output = dict(panel_source=digest(wire(bank)),pilot=digest(wire(report)),paths=paths,
                  panels=[panel(item["windows"],trees) for item in bank["panels"]])
    require(output["panels"],"no support")
    return output


if __name__=="__main__":
    from audit_loop import verify
    import audit_slots
    pilot = json.loads((loop.BASE/"pilot.json").read_bytes())
    audit_slots.verify(pilot,json.loads((loop.BASE/"pilot_lock.json").read_bytes()))
    require(verify(pilot),"historical verification")
    data = json.loads((loop.BASE/"lag_panel.json").read_bytes())
    out = rollout(data,pilot)
    save(loop.BASE/"lag_transfer.json",out)
    print(len(out["panels"]),"panels",len(out["panels"][0]["rules"]),"installed rules")
