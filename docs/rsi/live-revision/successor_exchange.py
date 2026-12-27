"""Evaluate counterfactual nominations without changing subsequent history."""
from fractions import Fraction as Q
import json

import gate
import loop
import native_check
from reader import digest, require, save, wire

CONTROLS = dict(start=gate.START, preliminary=gate.FIXED, reject=dict(entry=0,keep=0),
                withdraw=dict(entry=1,keep=0), retain=dict(entry=1,keep=1))
SETS = ("actual", "current", "available", "all", "controls", "perfect")


def optimum(offer):
    _, _, b, c = offer
    return max(Q(), b, b+c)/2


def best(offers):
    return max(map(optimum, offers))


def mean(values):
    values = tuple(values)
    return sum(values, Q())/len(values)


def signals(scores, parent):
    return tuple(a-b for a, b in zip(scores, parent, strict=True))


def group(episode, programs):
    scores, behavior = {}, {}
    for label, program in programs.items():
        obs = loop.play(program, episode)
        require(obs == native_check.forecast(program, episode), "module predictions")
        scores[label] = gate.means(obs)
        behavior[label] = "".join(z.action for z in obs[4:])
    bound = tuple(mean(map(optimum, wave)) for wave in episode[1:])
    require(all(all(a <= b for a, b in zip(s, bound, strict=True))
                for s in scores.values()), "invalid lower bound comparison")
    return scores, behavior, bound


def vote(program, history, observation):
    result, = gate.batch(program, history, (observation,))
    loop.check(program, history, (observation,), (result,))
    return result


def trial(state, proposal, offer, judgment):
    x, y, b, c = offer
    branch = state.begin(((x, y),), proposal=proposal).trial((b,)).finish((c,))
    require(gate.pack(branch.history[-1]) == gate.pack(judgment), "crossed branch")
    require(branch.history[:-1] == state.history, "modified prefix")
    return branch


def compare(record, state, history, scores, windows, pools, programs):
    parent = record["incumbent"]
    require(state.program.to_data() == parent, "wrong starting point")
    observed = record["slot"]
    base = gate.means(loop.play(parent, windows))
    require(mean(base[2:]) == Q(record["base"]), "wrong baseline")
    diff = {k: signals(v, base) for k, v in scores.items()}
    require(list(map(str, diff[observed])) == record["offers"], "incorrect offer")
    values = {name: best(diff[k] for k in labels) for name, labels in pools.items()}
    values["actual"] = optimum(diff[observed])
    chain = [values[k] for k in SETS if k != "controls"]
    require(chain == sorted(chain) and values["controls"] <= values["perfect"],
            "inconsistent ceilings")
    row = {}
    for key in pools["current"]:
        proposal = programs[key]
        offer = diff[key]
        act = vote(parent, history, offer)
        initial = vote(gate.START, history, offer)
        next_state = trial(state, proposal, offer, act)
        require(max(act.gain, initial.gain) <= optimum(offer), "impossible choice")
        row[key] = dict(offer=list(map(str, offer)), choice=act.action, gain=str(act.gain),
                        start=initial.action, start_gain=str(initial.gain))
        if key == observed:
            require(gate.pack(act) == record["decisions"]["self"] and
                    act.gain == Q(record["realized"])-Q(record["base"]) and
                    next_state.program.to_data() == record["installed"], "original decision")
            successor, update = next_state, act
    return dict(assignment=observed, crossed=row,
                bounds={k:str(values[k]) for k in SETS}), successor, history+(update,)


def summarize(records):
    require(records, "empty set")
    def fact(r):
        return r["crossed"][r["assignment"]]
    def within_mean(r, key):
        return mean(Q(a[key]) for a in r["crossed"].values())
    def opportunity(r, pos):
        return any(Q(z["offer"][pos]) < 0 for z in r["crossed"].values())
    return dict(decisions=len(records), pairings=sum(len(r["crossed"]) for r in records),
                possible={k:sum(Q(r["bounds"][k])>0 for r in records) for k in SETS},
                average_bound={k:str(mean(Q(r["bounds"][k]) for r in records)) for k in SETS},
                assigned=str(mean(Q(fact(r)["gain"]) for r in records)),
                negative_trial=sum(Q(fact(r)["offer"][2]) < 0 for r in records),
                negative_audit=sum(Q(fact(r)["offer"][3]) < 0 for r in records),
                any_negative_trial=sum(opportunity(r,2) for r in records),
                any_negative_audit=sum(opportunity(r,3) for r in records),
                crossed=str(mean(within_mean(r,"gain") for r in records)),
                start=str(mean(within_mean(r,"start_gain") for r in records)))


def study(pilot):
    require(not pilot["stopped"] and len(pilot["slots"]) == 39, "incomplete")
    generated = {label:r["program"] for label, r in pilot["slots"].items()}
    programs = dict(**generated, **CONTROLS)
    require(len(programs) == 44 and all(programs.values()), "missing or overwritten tree")
    paths = {label:data["path"] for label, data in pilot["paths"].items()}
    require(len(paths) == 9 and all(len(path)==5 for path in paths.values()), "schedule")
    states = {k:(native_check.library.State(), (), False) for k in paths}
    available = []
    log, rounds = [], []
    for i, episode in enumerate(loop.data()[1:6]):
        current = sorted({path[i]["slot"] for path in paths.values()})
        require(len(current) == (3 if i==0 else 9), "wrong number of calls")
        available.extend(current)
        scores, actions, bound = group(episode, programs)
        scores["perfect"] = bound
        pools = dict(current=current, available=available, all=tuple(generated),
                     controls=tuple(CONTROLS), perfect=("perfect",))
        for name, path in paths.items():
            state, history, changed = states[name]
            record = path[i]
            item, successor, prefix = compare(record, state, history, scores, episode,
                                              pools, programs)
            log.append(dict(path=name, revision=i+1, after=changed, **item))
            states[name] = (successor, prefix, changed or record["installed"]!=record["incumbent"])
        rounds.append(dict(revision=i+1, calls=len(current),
                           different_scores=len({scores[k] for k in current}),
                           different_actions=len({actions[k] for k in current}),
                           programs={k:dict(scores=list(map(str,s)), actions=actions.get(k))
                                     for k,s in scores.items()},
                           result=summarize(log[-len(paths):])))
    require(sorted(available) == sorted(generated), "unused delivery")
    return dict(pilot=digest(wire(pilot)), protocol=digest(loop.read(loop.BASE/"EXCHANGE.md")),
                before=summarize([r for r in log if not r["after"]]),
                after=summarize([r for r in log if r["after"]]), rounds=rounds, decisions=log)


if __name__ == "__main__":
    results = study(json.loads(loop.read(loop.BASE/"pilot.json")))
    save(loop.BASE/"exchange.json", results)
    print("before", results["before"])
    print("after", results["after"])
    for r in results["rounds"]:
        print(r["revision"], r["different_scores"], r["different_actions"], r["result"]["possible"])
