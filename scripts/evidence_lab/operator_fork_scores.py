"""Compare proposal quality before selection, under randomized error summaries."""
from __future__ import annotations

from collections import Counter
from functools import lru_cache
from hashlib import sha256
from math import fsum, hypot, sqrt
from statistics import stdev

from scripts.evidence_lab import operator_history, run_operator_forks as forks

policy = forks.run.policy
CONTROLS = ("mixed", "pooled", "parent", "empirical")
BRANCHES = policy.ACTIONS
UNIT = 80*200
CRITICAL = 3.1058065155392804


def permutation(deltas):
    """Within-packet swaps conditional on the position of the third arm."""
    if len(deltas)!=60 or any(type(v) is not int for v in deltas):
        raise ValueError("Expected 60 integer packet differences")
    observed=sum(deltas)
    count=0
    for draw in range(1,65536):
        bits=int.from_bytes(sha256(f"vf-fork-test-v1|{draw}".encode("ascii")).digest(),"big")
        negative=sum(v for i,v in enumerate(deltas) if (bits>>i)&1)
        count+=abs(observed-2*negative)>=abs(observed)
    return dict(count=count,draws=65535,p=(count+1)/65536)


def dispersion(rows):
    """Input contains every packet in order with common document columns, in raw units."""
    if len(rows)!=60 or len(rows[0])<2 or any(len(r)!=len(rows[0]) for r in rows):
        raise ValueError("Unpaired data")
    packets=[sum(r)/(len(r)*UNIT) for r in rows]
    grouped=[fsum(packets[j::12])/5 for j in range(12)]
    documents=[sum(col)/(60*UNIT) for col in zip(*rows,strict=True)]
    p=stdev(grouped)/sqrt(12)
    q=stdev(documents)/sqrt(len(documents))
    center=fsum(packets)/60
    half=CRITICAL*hypot(p,q)
    return dict(pp=center,adjusted=[center-half,center+half],parent_se=p,group_se=q,
                by_parent=grouped,by_packet=packets,by_group=documents,
                leave_parent=[(fsum(grouped)-v)/11 for v in grouped])


def evaluate(data, adaptation, groups, support):
    check=forks.check
    ids=set(forks.name(i,k) for i in forks.PACKETS for k in forks.ARMS)
    check(ids==set(data["results"])==set(data["usage"]) and
          len(adaptation)==4000 and len(groups)>=200 and all(len(g)==80 for g in groups),
          "Invalid study allocation")
    examples=policy.gains(adaptation)
    empirical={k:[1,100,1000,20,0,0] for k in BRANCHES}
    cases=Counter(row for group in groups for row in group)
    unique=list(cases)
    at={row:i for i,row in enumerate(unique)}
    order=[[at[r] for r in g] for g in groups]
    n=len(groups)*UNIT

    @lru_cache(maxsize=None)
    def costs(key):
        table=policy.fit(dict(zip(BRANCHES,key,strict=True)),examples)
        values=[]
        by_action=Counter()
        seen={}
        for row in unique:
            h,x,y,z=row
            features=h,x,y
            if features not in seen:
                seen[features]=policy.decide(table,h,x,y)
            amount=policy.costs(*seen[features],y,z)
            values.append(amount)
            by_action[policy.action(x,y)]+=cases[row]*amount
        return [sum(values[i] for i in group) for group in order],by_action

    methods=(*forks.ARMS,"parent","empirical")
    losses={k:{} for k in methods}
    totals={k:Counter() for k in methods}
    complete=[]
    origin={}
    for i in forks.PACKETS:
        path=forks.parent(i)
        parent=data["parents"][path]
        rules=dict(parent=parent,empirical=empirical)
        for k in forks.ARMS:
            slot=forks.name(i,k)
            r=data["results"][slot]
            check((r["packet"],r["arm"],r["parent"])==(i,k,path) and
                  bool(r["error"])==(r["proposal"] is None) and r["error"]==data["usage"][slot]["error"],
                  "Invalid relationship")
            rules[k]=r["proposal"] or parent
        if all(not data["results"][forks.name(i,k)]["error"] for k in forks.ARMS):
            complete.append(i)
        origin[str(i)]=path
        for k,prog in rules.items():
            key=tuple(tuple(prog[a]) if prog[a] is not None else None for a in BRANCHES)
            column,parts=costs(key)
            losses[k][str(i)]=column
            totals[k].update(parts)

    delivery={k:operator_history.totals([data["usage"][forks.name(i,k)] for i in forks.PACKETS])
              for k in forks.ARMS}
    means={k:sum(map(sum,losses[k].values()))/(60*n) for k in methods}
    parts={k:{a:totals[k][a]/(60*n) for a in BRANCHES} for k in methods}
    tests={}
    swaps={}
    for k in CONTROLS:
        differences=[[b-a for b,a in zip(losses[k][str(i)],losses["paired"][str(i)],strict=True)]
                     for i in forks.PACKETS]
        tests[k]=dispersion(differences)
        tests[k]["action_pp"]={a:parts[k][a]-parts["paired"][a] for a in BRANCHES}
        check(abs(fsum(tests[k]["action_pp"].values())-tests[k]["pp"])<1e-10,"Lost branch")
        tests[k]["complete_pp"]=(sum(sum(differences[i-1]) for i in complete)/(n*len(complete))
                                  if complete else None)
        if k in forks.ARMS:
            swaps[k]=permutation(list(map(sum,differences)))
    criteria=dict(support=support,delivery=all(v["success"]>=48 for v in delivery.values()),
                  useful=all(v["adjusted"][0]>.01 for v in tests.values()),
                  randomized=all(v["p"]<.025 for v in swaps.values()))
    criteria["generation_benefit"]=all(criteria.values())
    report=dict(origin=origin,groups=len(groups),complete=complete,means=means,action_pp=parts,
                contrasts=tests,randomization=swaps,delivery=delivery,criteria=criteria)
    return losses,report
