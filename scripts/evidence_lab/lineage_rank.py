"""Relative value of search, selection and direct use of feedback.

All scores are integer numerators. The reference learner is restored after
each counterfactual offer. Assessment does not update a stored rule.
"""
from collections import Counter
from scripts.evidence_lab import run_lineage as run, check_lineage as independent
from scripts.evidence_lab.lineage_statistics import RANK

policy = run.policy
PATHS = tuple(map(str,run.PATHS))
CHANGES = ((1,2),(2,3),(3,4),(4,5),(1,5))
ONLINE = ("history","first","local")
VARIANTS = ("no_memory","no_generator","no_decision","no_withdraw")


def references(prior, groups):
    points = {k:[] for k in ("leader","uniform",*ONLINE)}
    best = max(range(16),key=prior.__getitem__)
    for group in groups:
        credit = Counter()
        history = [4*x for x in prior]
        for review in group:
            local = [0]*16
            for i in (0,3,6):
                x,y,z = review[i:i+3]
                scores = dict(history=history,first=x,local=[a+b for a,b in zip(local,x,strict=True)])
                credit["uniform"] += 25*(sum(y)+sum(z))
                credit["leader"] += 400*(y[best]+z[best])
                for k,vector in scores.items():
                    j = max(range(16),key=lambda t:(vector[t],prior[t],-t))
                    credit[k] += 400*(y[j]+z[j])
                for t in range(16):
                    history[t] += x[t]+y[t]+z[t]
                    local[t] += x[t]+y[t]+z[t]
        for k in points:
            points[k].append(credit[k])
    return points


def ablate(rule, setting):
    if setting=="no_generator":
        return dict(rule,generate=rule["generate"][:5]+[0]*3)
    if setting=="no_decision":
        masked={}
        for key in ("trial","review"):
            masked[key]=rule[key][:-4]+[0,0,0]+rule[key][-1:]
        return dict(rule,**masked)
    return rule


def references_leader(prior,groups):
    best=max(range(16),key=prior.__getitem__)
    return [400*sum(pool[best] for review in group for j,pool in enumerate(review) if j%3)
            for group in groups]


def evaluate(rule, prior, groups, setting):
    search_rule = ablate(rule,setting)
    leader = policy.leader(prior)
    total = Counter()
    actions = {k:Counter() for k in policy.BRANCHES}
    series = []
    for group in groups:
        data = policy.replay(search_rule,prior,group,memory=setting!="no_memory",
                             withdrawal=setting!="no_withdraw")
        if setting=="standard":
            run.check(independent.replay(rule,prior,group)==data,"Ranking action mismatch")
        group_total=0
        top = leader.index(100)
        for index, (before, offer, x, y, z, branch, value) in enumerate(data):
            a=actions[branch]
            a["n"]+=1
            a["distinct_offer"]+=offer!=before
            a["different_y"]+=(before if branch=="R" else offer)!=leader
            a["different_z"]+=(offer if branch=="A" else before)!=leader
            gain=y*(branch!="R")+z*(branch=="A")
            a["gain"]+=gain
            review=group[index//3]
            start=3*(index%3)
            static=100*(review[start+1][top]+review[start+2][top])
            for name,d in (("immediate",gain),("leader",value-static)):
                a[name+"_better"]+=d>0
                a[name+"_worse"]+=d<0
                a[name+"_tied"]+=d==0
            a["leader_delta"]+=value-static
            a["positive"]+=z>0
            a["negative"]+=z<0
            a["terminal_error"]+=z<0 if branch=="A" else z>0
            a["regret"]+=max(0,y,y+z)-y*(branch!="R")-z*(branch=="A")
            group_total+=value
        series.append(group_total*4)
    for a in actions.values():
        total.update(a)
    run.check(total["n"]==18*len(groups),"Opportunity count")
    run.check(sum(series)==4*total["leader_delta"]+sum(references_leader(prior,groups)),
              "Leader attribution")
    return series,dict(total=dict(total),branches={k:dict(v) for k,v in actions.items()})


def matched(rules, prior, groups):
    """Counterfactual proposals share the G1 pre-decision state, including its errors."""
    values=[[] for _ in rules]
    sizes=[0 for _ in rules]
    for group in groups:
        anchor=policy.Search(rules[0],prior)
        totals=[0]*len(rules)
        for review in group:
            anchor.start_review()
            for i in (0,3,6):
                x,y,z=review[i:i+3]
                offers=[]
                for j,rule in enumerate(rules):
                    anchor.rule=rule
                    weights=anchor.propose(x)[0]
                    offers.append(weights)
                    totals[j]+=4*(policy.dot(weights,y)+policy.dot(weights,z))
                    sizes[j]+=weights!=offers[0]
                anchor.rule=rules[0]
                row=anchor.observe(x,y,z)
                run.check(row[1]==offers[0],"Changed anchor")
        for j,total in enumerate(totals):
            values[j].append(total)
    return values,sizes


def _signature(rule):
    return tuple(tuple(rule[k]) for k in ("generate","mass","trial","review"))


def single_methods(groups):
    """All pure fixed methods, including the best in hindsight, for description only."""
    return [[400*sum(pool[k] for review in group for j,pool in enumerate(review) if j%3)
             for group in groups] for k in range(16)]


def ranking(prior,groups,ledger):
    history=ledger["histories"]
    cache={}
    def score(rule,setting="standard"):
        key=(_signature(rule),setting)
        if key not in cache:
            cache[key]=evaluate(rule,prior,groups,setting)
        return cache[key]

    credit,offered,changes,actions={}, {}, {}, {}
    for arm in run.ARMS:
        credit[arm],offered[arm],actions[arm]={},{},{}
        for p in PATHS:
            events=history[f"{p}-{arm}"]
            run.check(len(events)==5,"Five generations required")
            retained=[score(e["retained"]) for e in events]
            credit[arm][p]=[t[0] for t in retained]
            actions[arm][p]=[t[1] for t in retained]
            offered[arm][p]=[score(e["proposal"] or e["before"])[0] for e in events]
            if arm=="adaptive":
                changes[p]=[e["retained"] for e in events]
    variants={k:{} for k in VARIANTS}
    common,changed={},{}
    for p,rules in changes.items():
        for k in VARIANTS:
            variants[k][p]=[score(rule,k)[0] for rule in rules]
        common[p],changed[p]=matched(rules,prior,groups)

    static=single_methods(groups)
    reference=references(prior,groups)
    run.check(static[prior.index(max(prior))]==reference["leader"],"Historical leader column")
    run.check([sum(column) for column in zip(*static,strict=True)]==
              [16*v for v in reference["uniform"]],"Static mixtures")
    return dict(unit=RANK,groups=len(groups),credit=credit,offered=offered,variants=variants,
                actions=actions,common=common,changed=changed,reference=reference,static=static,
                verified_distinct_programs=sum(k[1]=="standard" for k in cache))


def minus(a,b):
    return [v-w for v,w in zip(a,b,strict=True)]


def contrasts(data):
    output={}
    for p in PATHS:
        series=data["credit"]["adaptive"][p]
        other=data["variants"]
        memory=[minus(v,w) for v,w in zip(series,other["no_memory"][p],strict=True)]
        common=data["common"][p]
        def add(k,a,b):
            output.setdefault(k,[]).append(minus(a,b))
        for label,values in (("credit",series),("memory",memory),("generator",common)):
            for a,b in CHANGES:
                add(f"{label}_{a}_{b}",values[b-1],values[a-1])
        add("vs_g3",series[-1],series[2])
        for arm in ("blind","mixed","fixed"):
            add("vs_"+arm,series[-1],data["credit"][arm][p][-1])
        for ref,vector in data["reference"].items():
            add("vs_"+ref,series[-1],vector)
        for variant in ("no_memory","no_withdraw"):
            add("vs_"+variant,series[-1],other[variant][p][-1])
        proposals=data["offered"]["adaptive"][p]
        for g in (1,3):
            add(f"proposal_g{g}",proposals[-1],proposals[g-1])
        for arm in ("blind","mixed","fixed"):
            add("proposal_"+arm,proposals[-1],data["offered"][arm][p][-1])
    run.check(len(output)==31,"Ranking contrast inventory")
    return output
