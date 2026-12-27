"""Conditional effects of withholding evidence, distinct from proposal writing."""
from collections import Counter
from fractions import Fraction as Q
import json

import gate
import loop
import second_gate
from exposure import Outcome
from reader import digest, require, save, wire

DROPS = dict(missed=lambda r:not r.tried and r.target>0,
             harmful_trial=lambda r:r.tried and r.target<0,
             premature=lambda r:r.action=="W" and r.c>0,
             harmful_keep=lambda r:r.action=="A" and r.c<0)
MODES = ("full","cold","executed","reassigned")
COMPARISONS = ("initial","fixed","accept","withdraw","refuse","cold","executed",*DROPS)


def memories(rows, mode):
    if mode=="executed":
        return tuple(h for h in rows if h.tried),tuple(h for h in rows if h.action=="A")
    if mode=="cold":
        return (),()
    if mode in DROPS:
        rows = tuple(h for h in rows if not DROPS[mode](h))
    else:
        require(mode=="full","exposure")
    return rows,rows


def limited(rule, history, offers, mode):
    entry, keep = memories(history,mode)
    pairs = tuple(r[:2] for r in offers)
    tried = gate.Sealed(entry,"entry").choices(rule,pairs)
    kept = gate.Sealed(keep,"keep").choices(rule,pairs,tuple(r[2] for r in offers))
    rows = tuple(Outcome(x+y>0,a,k,b,c) for (x,y,b,c),a,k in zip(offers,tried,kept,strict=True))
    for h,stage in ((entry,0),(keep,1)):
        past = tuple((r.early,r.tried,r.continuation,r.b,r.c) for r in h)
        require(all((z.tried,z.continuation)[stage]==second_gate.decide(rule,past,*o[:3])[stage]
                    for z,o in zip(rows,offers,strict=True)),"censored control")
    return rows


def experience(rule,episode,mode):
    """The score always uses factual (b,c), even with misinformation in memory."""
    require(mode in MODES,"control")
    altered = mode=="reassigned"
    exposed = loop.reassign(episode)[0] if altered else episode
    outcomes = history = ()
    for current,shown in zip(episode,exposed,strict=True):
        actual = limited(rule,history,current,"full" if altered else mode)
        outcomes += actual
        history += gate.batch(rule,history,shown) if altered else actual
    if mode=="full":
        require(loop.play(rule,episode)==outcomes,"different factual histories")
    return outcomes


def checkpoint(rule,episode):
    samples = {m:experience(rule,episode,m) for m in MODES}
    values = {k:sum(gate.means(v))/4 for k,v in samples.items()}
    effects = {}
    for name in MODES[1:]:
        changes = [a.gain-b.gain for a,b in zip(samples["full"][4:],samples[name][4:],strict=True)]
        gap = values["full"]-values[name]
        require(gap==sum(changes)/16,"paired increment")
        effects[name] = dict(gain=str(gap),help=sum(i>0 for i in changes),
                             harm=sum(i<0 for i in changes))
    return dict(values={k:str(v) for k,v in values.items()},effects=effects,
                audit={k:gate.account(v[4:]) for k,v in samples.items()})


def transitions(a,b):
    require(len(a)==len(b),"pairing")
    change = [x.gain-y.gain for x,y in zip(a,b,strict=True)]
    return dict(gain=str(sum(change,Q())),help=sum(c>0 for c in change),harm=sum(c<0 for c in change),
                actions=dict(Counter(y.action+x.action for x,y in zip(a,b,strict=True))),
                forced=sum(x.continuation!=y.continuation for x,y in zip(a,b,strict=True)))


def decode(value):
    e,t,k,b,c = value
    return Outcome(e,t,k,Q(b),Q(c))


def path(data):
    full = ()
    alternatives = {k:[] for k in COMPARISONS}
    findings = []
    for g,r in enumerate(data["path"],1):
        if r["offers"] is None:
            require(r["action"]=="F" and r["realized"]==r["base"],"undelivered")
            continue
        offers = (tuple(map(Q,r["offers"])),)
        actual, = limited(r["incumbent"],full,offers,"full")
        require(gate.pack(actual)==r["decisions"]["self"] and
                actual.gain==Q(r["realized"])-Q(r["base"]),"reconstruction")
        for name in alternatives:
            if name in r["decisions"]:
                comparison = decode(r["decisions"][name])
            else:
                comparison, = limited(r["incumbent"],full,offers,name)
                if name in DROPS and comparison.action!=actual.action:
                    findings.append(dict(revision=g,drop=name,from_action=comparison.action,
                                         to=actual.action,gain=str(actual.gain-comparison.gain)))
            alternatives[name].append(comparison)
        full += (actual,)
    return dict(actual=gate.account(full),comparisons={k:transitions(full,v)
                for k,v in alternatives.items()},responses=findings)


def summarize(report):
    require(not report["stopped"],"no final readout")
    final = loop.data()[-1]
    cache = {}
    by_line, branches = {}, {}
    for arm in loop.ARMS:
        all_rows, actions = [], []
        who = []
        for p in loop.SEQS:
            name = f"{p}-{arm}"
            record = report["paths"][name]
            analysis = path(record)
            scores = []
            for i,rule in enumerate([gate.START]+[r["installed"] for r in record["path"]]):
                key = digest(wire(rule))
                if key not in cache:
                    cache[key] = checkpoint(rule,final)
                expected = record["readout"][i]["value"]
                require(cache[key]["values"]["full"]==expected,"checkpoint")
                scores.append(key)
            by_line[name] = dict(analysis=analysis,checkpoints=scores)
            who.append(name)
            all_rows += record["path"]
            actions += [r["action"] for r in record["path"]]
        forecasts = [decode(r["decisions"]["self"]) for r in all_rows if r["offers"] is not None]
        paired = {}
        for k in COMPARISONS:
            items = [by_line[n]["analysis"]["comparisons"][k] for n in who]
            paired[k] = dict(mean=str(sum(Q(i["gain"]) for i in items)/len(actions)),
                             help=sum(i["help"] for i in items),harm=sum(i["harm"] for i in items),
                             transitions=dict(sum((Counter(i["actions"]) for i in items),Counter())))
        values = {}
        for i in range(6):
            series = [cache[by_line[n]["checkpoints"][i]] for n in who]
            vv = {m:sum(Q(item["values"][m]) for item in series)/len(who) for m in MODES}
            vv.update(increment=vv["full"]-vv["cold"])
            values[str(i)] = {k:str(x) for k,x in vv.items()}
        branches[arm] = dict(scheduled=len(actions),actions=dict(Counter(actions)),
                programs_retained=sum(r["incumbent"]!=r["installed"] for r in all_rows),
                absolute=str(sum(Q(r["realized"]) for r in all_rows)/len(actions)),
                delayed=gate.account(forecasts),comparisons=paired,evaluation=values)
    return dict(pilot=digest(wire(report)),rules=cache,paths=by_line,arms=branches,
                fixed=checkpoint(gate.FIXED,final))


if __name__=="__main__":
    out = summarize(json.loads((loop.BASE/"pilot.json").read_bytes()))
    save(loop.BASE/"diagnostics.json",out)
    for arm,r in out["arms"].items():
        print(arm,r["actions"],"changed",r["programs_retained"],"absolute",float(Q(r["absolute"])))
        for g in ("0","1","3","5"):
            print(g,{k:round(float(Q(v)),6) for k,v in r["evaluation"][g].items()})
