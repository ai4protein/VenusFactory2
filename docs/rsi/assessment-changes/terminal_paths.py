"""Generate one probability and an audit trail per alternative procedure on a future manuscript."""
from dataclasses import replace

import editions as e
from editions import need
from agent.scientist.evidence_lab import dated_review as d
from agent.scientist.evidence_lab import forecast_review as q
import feedback as f
import schedule


def coordinate(case):
    prefix,b,arm,g = case.split("-")
    need(prefix == "edition33" and case == schedule.label(int(b),arm,int(g)))
    return int(b),arm,int(g)


def roster():
    return tuple(key for g in schedule.ROUNDS for batch in schedule.groups(g) for key in batch)


def histories(public):
    names = roster()
    need(len(names) == len(set(names)) == len(public) == schedule.COUNT)
    need([r["case"] for r in public] == list(names))
    rules = {item["case"]:item["rule"] for item in public}
    data = {}
    for case in names:
        b,arm,g = coordinate(case)
        prior = schedule.predecessors(b,arm,g)
        need(len(prior) == g-1 and all(v in data for v in prior))
        data[case] = tuple(rules[v] for v in [*prior,case])
    return data


def decisions(episode, versions, *, cross):
    """All variants see the same observations. No test label is accepted."""
    need(type(cross) is bool and (not cross or len(versions) == 5))
    trial = f.task(episode)
    rule = f.current(versions)
    seq = f.offer(versions,teaching=False)
    first = seq[0]
    held = tuple(None if v is None else replace(v,install=first.install,
                 restore=first.restore,update=first.update) for v in seq)
    paths = {
        "J":d.advise(rule,episode.path),
        "E":d.succession(trial,seq),
        "F":d.succession(trial,seq,authority="frozen"),
        "P":d.succession(trial,seq,authority="empirical"),
        "M":d.advise(rule,episode.path,forget=True),
        "N":d.succession(trial,seq,authority="forget"),
        "U":d.succession(trial,seq,adapt=False),
        "H":d.advise(replace(rule,update=first.update),episode.path),
        "V":d.succession(trial,held),
    }
    for a,b in zip(paths["F"],paths["V"],strict=True):
        need(a.version == b.version and a.menu == b.menu and a.choice == b.choice and a.memory == b.memory)
    if cross:
        old = f.current(versions[:3])
        paths["J35"] = d.advise(replace(old,update=rule.update),episode.path)
        paths["J53"] = d.advise(replace(rule,update=old.update),episode.path)
    cold = q.forecast(rule,(),trial.target)
    corrected = q.forecast(rule,trial.observations,trial.target)
    result = dict(C=cold,D=corrected)
    for key,decisions in paths.items():
        need(len(decisions) == 4 and all(len(v.predictions) == 1 for v in decisions))
        result[key] = decisions[-1].predictions[0]
    need(all(e.integer(v,10,990) for v in result.values()))
    recorded = {key:[step.export() for step in branch] for key,branch in paths.items()}
    return dict(forecasts=result,traces=recorded)


def forecasts(ep):
    fixed = ep.alternatives()
    fixed["local"] = e.averaged((sum(ep.known)+1)*1000,6)
    (keep,install,back),choice = ep.comparison()
    baseline = dict(keep=keep,install=install,back=keep if back is None else back,
                    prefix=(keep,install,back)[choice])
    return fixed,baseline


def project(index,episode,programs):
    need(e.integer(index,0,229))
    fixed,common = forecasts(episode)
    result = {}
    for name,earlier in programs.items():
        _,arm,g = coordinate(name)
        need(len(earlier) == g)
        parsed = tuple(f.p.Rule.parse(v) if v is not None else None for v in earlier)
        result[name] = decisions(episode,parsed,cross=arm == "paired" and g == 5)
    return dict(index=index,fixed=fixed,comparison=common,programs=result)
