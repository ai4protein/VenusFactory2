"""Development information only. No held wave is an argument of inspect()."""
from collections import defaultdict
import json
import sys

from controls import blind, decide, development, summary
from menu import AUDIT, DEN, SCALE, HERE, digest, need, pack, read_cases, save


def report(rule,journals):
    decisions=decide(rule,blind(journals))
    baseline=decide(AUDIT,blind(journals))
    bins=defaultdict(list)
    for group,taken,audited in zip(journals,decisions,baseline,strict=True):
        for case,action,leader in zip(group,taken,audited,strict=True):
            x=case.features
            lower=max(x[0]-x[2],x[1]-x[3])
            key=str(action)+str(leader)+str(int(lower>0))
            bins[key].append((case,action))
    metrics={}
    for k,records in sorted(bins.items()):
        n=len(records)
        benefit=[sum(c.losses[0]-c.losses[i] for c,_ in records) for i in (1,2)]
        cost=sum(c.harm(i) for c,i in records)
        preferred=[sum(c.best()==(i,) for c,_ in records) for i in range(3)]
        metrics[k]=[n,sum(c.harm(i)>0 for c,i in records),
                    *[round(x*SCALE/(n*DEN),3) for x in (cost,*benefit)],*preferred]
    return dict(active=summary(decisions,journals),audit=summary(baseline,journals),
                groups=len(journals),bins=metrics)


def display(rule,wave,arm):
    if arm=="absent":
        return None
    need(arm in ("matched","reassigned"))
    return report(rule,wave[int(arm=="reassigned")])


def inspect(flow,waves):
    jobs=[j for w in waves for j in w[0]]
    wrong=[j for w in waves for j in w[1]]
    need(list(map(lambda w:len(w[0]),waves))==flow["sizes"][:4])
    observed=decide(AUDIT,blind(jobs))
    counts={name:[0]*3 for name in ("win","harm","exercised")}
    altered=variable=0
    distinct=[0]*4
    totals=[0]*5
    n=0
    for group,other,moves in zip(jobs,wrong,observed,strict=True):
        flags={k:set() for k in counts}
        changed=False
        varies=False
        for case,rotated,chosen in zip(group,other,moves,strict=True):
            need(case.features==rotated.features)
            changed |= case.best()!=rotated.best()
            losses=case.losses
            distinct[len(set(losses))]+=1
            varies |= min(losses)!=max(losses)
            for i,v in enumerate(losses):
                if (min(losses[:i]+losses[i+1:])-v)*10000>=DEN:
                    flags["win"].add(i)
                if (v-min(losses))*10000>=DEN:
                    flags["harm"].add(i)
                if chosen==i and case.harm(i)*10000>=DEN:
                    flags["exercised"].add(i)
            for i,v in enumerate((*losses,losses[chosen],min(losses))):
                totals[i]+=v
            n+=1
        for k in flags:
            for i in flags[k]:
                counts[k][i]+=1
        altered+=changed
        variable+=varies
    display_hashes=[[digest(pack(report(AUDIT,v))) for v in wave] for wave in waves]
    gap=min(totals[:4])-totals[-1]
    conditions=dict(support=flow["support"]>=20,development=min(flow["sizes"][:4])>=16,
                    evaluation=sum(flow["sizes"][4:])>=64,rotated=altered>=16,
                    visible=all(a!=b for a,b in display_hashes),room=gap*10000>=DEN*n)
    for criterion,values in counts.items():
        for index,value in enumerate(values):
            conditions[criterion+"_"+str(index)]=value>=8
    return dict(counts=counts,journals=len(jobs),cases=n,variable=variable,distinct=distinct,
                changed=altered,losses=[round(t*SCALE/(n*DEN),9) for t in totals],
                room=round(gap*SCALE/(n*DEN),9),reports=display_hashes,
                checks=conditions,advance=all(conditions.values()))


def compute():
    from project import FLOW, load
    panel=load()
    waves=read_cases()
    from check_screen import check
    flow=json.loads(FLOW.read_bytes())
    info=inspect(flow,waves)
    check(waves,flow,info)
    info["comparison"]=development(panel,waves)
    return info


if __name__=="__main__":
    need(sys.argv[1:] in (["--write"],["--check"]))
    results=compute()
    target=HERE/"qualification.json"
    if sys.argv[1]=="--write":
        save(target,results)
    need(target.read_bytes()==pack(results))
    print(results["advance"],digest(pack(results)))
