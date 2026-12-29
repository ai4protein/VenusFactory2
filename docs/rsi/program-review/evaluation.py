"""Freeze policies first, then choices on masked cases. Score only after both commitments."""
from functools import lru_cache
import json
from math import fsum
import sys

import authors
import intervals
from controls import blind, controls, decide, loss_vector, mixture, summary
from menu import (ARMS, DEN, HERE, SCALE, Selector, close, digest, evidence, labels, menus,
                  need, pack, policies, predictions, read_cases, save)
from project import FLOW, LOCKED, load

DECISIONS=HERE/"decisions.json"
RELEASE=HERE/"evaluation.json"
RESULT=HERE/"result.json"


def mask(held):
    return [[[[p,y[:16]] for p,y in journal] for journal in group] for group in held]


def prepare(panel,masked):
    sets=menus(True)
    models=policies(panel,dict.fromkeys(v for group in sets for v in group))
    inputs=[]
    for group in masked:
        for row in group:
            need(len(row)==2 and all(len(p)==20 and len(y)==16 for p,y in row))
            audit,future=predictions(row,panel["prior"],models)
            inputs.append(tuple(evidence(tuple(audit[v] for v in case),
                                         tuple(future[v] for v in case),labels(row,12))
                                for case in sets))
    return tuple(inputs),sets,models


def commit(inputs,programs,development):
    locked=controls([j for w in development for j in w[0]])
    compare={k:decide(v,inputs) for k,v in locked.items()}
    choose=lru_cache(maxsize=None)(lambda rule:decide(rule,inputs))
    decisions={}
    for arm in ARMS:
        lines=sorted((row for row in programs["lines"] if row["arm"]==arm),key=lambda r:r["line"])
        need([row["line"] for row in lines]==[0,1,2])
        decisions[arm]=[[choose(Selector(rule)) for rule in row["active"]] for row in lines]
        need(all(len(line)==5 and line[0]==compare["audit"] for line in decisions[arm]))
    return dict(inputs=digest(pack(inputs)),fixed=compare,constant=locked["constant"].action,arms=decisions)


def exact_gains(plan,cases):
    """Keep the threshold comparison in whole SSE units, including exact ties."""
    def loss(choices):
        return sum(c.losses[i] for items,j in zip(choices,cases,strict=True)
                   for i,c in zip(items,j,strict=True))
    final=sum(loss(path[4]) for path in plan["arms"]["matched"])
    denominator=3*sum(map(len,cases))*DEN
    need(denominator and all(len(j)==len(cases[0]) for j in cases))
    numerators={k:SCALE*(3*loss(d)-final) for k,d in plan["fixed"].items()}
    tests={k:(v>=denominator if k in ("keep","audit") else v>0) for k,v in numerators.items()}
    return {k:v/denominator for k,v in numerators.items()},tests


def units(choices,cases):
    return [sum(c.losses[i] for c,i in zip(j,acts,strict=True))
            for j,acts in zip(cases,choices,strict=True)]


def summarize(plan,cases,sizes):
    n=len(cases)
    need(n==sum(sizes) and digest(pack(blind(cases)))==plan["inputs"])
    controls={k:summary(d,cases) for k,d in plan["fixed"].items()}
    raw={}
    scores={}
    tables={}
    for a,paths in plan["arms"].items():
        scores[a]=[[loss_vector(d,cases) for d in line] for line in paths]
        raw[a]=[[units(d,cases) for d in line] for line in paths]
        tables[a]=[summary([j for row in paths for j in row[g]],cases*3) for g in range(5)]
    ci=intervals.summarize(raw,sizes,unit=DEN*len(cases[0]))
    gains,tests=exact_gains(plan,cases)
    for k in ARMS[1:]:
        tests["change_"+k]=ci["contrasts"]["vs_"+k]["mean"]>0
    tests.update(sustained=ci["sustained"],stable=ci["stable"])
    return dict(fixed=controls,summary=tables,scores=scores,contrasts=ci,gains=gains,tests=tests,
                pass_all=all(tests.values()))


def score(plan,panel,held,sets,models,programs):
    cases=[]
    comparison=[]
    for group in held:
        for row in group:
            comparison.append(mixture(row,panel["prior"]))
            cases.append(close(row,row,panel["prior"],models,sets)[0])
    results=summarize(plan,cases,list(map(len,held)))
    results["expectations"]=expectations(programs,plan,cases)
    results["mixture"]=SCALE*fsum(comparison)/len(comparison)
    return results


def expectations(programs,plan,cases):
    """Check each stated local expectation and overall loss on the very same journals."""
    rows=[]
    for path in programs["lines"]:
        arm,line=path["arm"],path["line"]
        decisions=plan["arms"][arm][line]
        for g,event in enumerate(path["events"],1):
            metric=event["rule"]["prediction"]
            def totals(actions):
                items=[(case,i) for journal,codes in zip(cases,actions,strict=True)
                       for case,i in zip(journal,codes,strict=True)]
                loss=sum(case.losses[i] for case,i in items)
                target=authors.PREDICTIONS.index(metric)-1
                component=loss if target<0 else sum(case.harm(i) for case,i in items if target==i)
                return loss,component
            previous=totals(decisions[g-1])
            current=totals(decisions[g])
            changes=[SCALE*(a-b)/(DEN*sum(map(len,cases))) for a,b in zip(previous,current,strict=True)]
            rows.append(dict(arm=arm,line=line,g=g,metric=metric,gain=changes[0],
                             target_gain=changes[1],met=previous[1]>current[1]))
    return rows


def confirm(path,value,write):
    if write and not path.exists():
        save(path,value)
    need(not path.is_symlink() and path.read_bytes()==pack(value))


def main(write=False):
    programs,usage=authors.verify()
    need(authors.complete(usage))
    panel=load()
    stats=json.loads(FLOW.read_bytes())
    need(not RELEASE.exists() or DECISIONS.exists())
    need(not RESULT.exists() or RELEASE.exists())
    raw=(LOCKED if write else RELEASE).read_bytes()
    need(digest(raw)==stats["held"])
    held=json.loads(raw)
    need(list(map(len,held))==stats["sizes"][4:])
    inputs,sets,models=prepare(panel,mask(held))
    plan=commit(inputs,programs,read_cases())
    confirm(DECISIONS,plan,write)
    confirm(RELEASE,held,write)
    result=score(plan,panel,held,sets,models,programs)
    result["accounting"]=usage
    confirm(RESULT,result,write)
    print(result["tests"],digest(pack(result)))


if __name__=="__main__":
    need(sys.argv[1:] in (["--write"],["--check"]))
    main(sys.argv[1]=="--write")
