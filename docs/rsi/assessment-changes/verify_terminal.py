"""Independent calculation from public program strings, without the Scientist interpreter."""
from collections import Counter

from editions import need,pack
import access_oracle as alg
import edition_oracle as oracle


def registry(public):
    arms = ("paired","withheld","displaced")
    names = []
    for b in range(12):
        for i in range(1,6):
            for label in (("shared",) if i == 1 else arms if i <= 3 else (*arms,"swapped")):
                names.append("edition33-%02d-%s-%d" % (b,label,i))
    need(len(names) == 180 and Counter(names) == Counter(r["case"] for r in public))
    recipes = {}
    for row in public:
        rule = row["rule"]
        need((rule is None and row["status"] == "invalid_expression") or
             (rule is not None and row["status"] == "valid"))
        recipes[row["case"]] = None if rule is None else alg.canonical(rule)
    result = {}
    for case in names:
        _,block,arm,last = case.split("-")
        versions = [recipes[f"edition33-{block}-shared-1"]]
        for g in range(2,int(last)+1):
            treatment = "paired" if g in (2,3) and arm == "swapped" else arm
            versions.append(recipes[f"edition33-{block}-{treatment}-{g}"])
        result[case] = tuple(versions)
    return result


def fallback(hist):
    valid = [r for r in hist if r is not None]
    return valid[-1] if valid else alg.ZERO


def compute(index, trials, updates, extras):
    past = trials.known
    x = oracle.view(trials.cases)
    base = updates[0] if updates[0] is not None else alg.ZERO
    reviewer = fallback(updates)
    versions = [base] + [None]*(5-len(updates)) + list(updates[1:])
    need(len(versions) == 5)
    common = [list(col) for col in trials.values]
    prefixes, hot = [],[]
    for item in versions:
        if item is None:
            prefixes.append(None)
            hot.append(None)
        else:
            a,b = oracle.predict(x,past,item)[:2]
            prefixes.append(a)
            hot.append(b)
    raw,adapted = oracle.predict(x,past,reviewer)[:2]
    choices = {}
    for name, frozen, cold, forget, heuristic in (
        ("E",False,False,False,False),("F",True,False,False,False),
        ("P",False,False,False,True),("N",False,False,True,False),("U",False,True,False,False)
    ):
        mode = "empirical" if heuristic else "forget" if forget else "frozen" if frozen else "active"
        path = alg.journey(past,prefixes if cold else hot,versions,authority=mode)
        choices[name] = alg.entries(path)
    # Replacing the three review functions in every version must reproduce
    # the frozen reviewer, including changes in responsibility.
    audit = [None if rule is None else {**rule,**{j:base[j] for j in ("update","restore","install")}}
             for rule in versions]
    choices["V"] = alg.entries(alg.journey(past,hot,audit))
    judges = {"J":reviewer,"M":reviewer,"H":dict(reviewer,update=base["update"])}
    if extras:
        old = fallback(updates[:3])
        judges["J35"] = dict(reviewer,install=old["install"],restore=old["restore"])
        judges["J53"] = dict(old,install=reviewer["install"],restore=reviewer["restore"])
    for name,judge in judges.items():
        mode = "forget" if name == "M" else "active"
        choices[name] = alg.entries(alg.journey(past,common,[judge],rotation=index%4,authority=mode))
    answers = {"C":raw[4],"D":adapted[4]}
    for key,steps in choices.items():
        _,_,_,chosen,forecasts = steps[3]
        need(len(forecasts[chosen]) == 1)
        answers[key] = forecasts[chosen][0]
    return dict(forecasts=answers,traces=choices)


def fixed(index, trials):
    track = [list(v) for v in trials.values]
    a,b,c,d,f = [r[-1] for r in track]
    rates = dict(basic=a,rich=b,position=c,fast=d,slow=f,pooled=trials.cases[4].pooled,
                 average=alg.nearest(a+b+c,3),persistence=10,local=alg.nearest(1000*(1+sum(trials.known)),6))
    steps = alg.journey(trials.known,track,[],rotation=index%4,authority="empirical")
    _,_,_,chosen,options = steps[-1][0]
    primary = dict(keep=options[0][0],install=options[1][0],back=(options[2] or options[0])[0],
                   prefix=options[chosen][0])
    return rates,primary


def confirm(index, trials, programs, raw):
    need(set(raw) == {"index","fixed","comparison","programs"} and raw["index"] == index)
    rates,primary = fixed(index,trials)
    need(pack(raw["fixed"]) == pack(rates) and pack(raw["comparison"]) == pack(primary))
    need(set(raw["programs"]) == set(programs))
    for name,updates in programs.items():
        decision = compute(index,trials,updates,name.endswith("-paired-5"))
        need(pack(decision) == pack(raw["programs"][name]),"different decision, stack, credit or forecast")
