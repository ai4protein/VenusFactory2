from collections import Counter
import selector as s
from selector import need


def summarize(cases):
    stats={}
    for action in (*s.ACT,"all","prior_tied","prior_not_tied"):
        data=[r for r in cases if action=="all" or r[4]==action or
              (action=="prior_tied" and r[5].startswith("tied_")) or
              (action=="prior_not_tied" and not r[5].startswith("tied_"))]
        stats[action]=dict(n=len(data),benefit=sum(r[7]>0 for r in data),
                           harm=sum(r[7]<0 for r in data),tie=sum(r[7]==0 for r in data),
                           points=sum(r[6] for r in data),net=sum(r[7] for r in data))
        stats[action]["conditional_accuracy"]=stats[action]["points"]/(2*len(data)) if data else None
    return stats


def calculate(rules,test):
    rules=dict(rules,direct=s.parse("+01uoo"),proxy=s.parse("+01poo"))
    base={}
    paths={}
    for name,rule in rules.items():
        _,cases=s.evaluate(test,rule)
        _,forced=s.evaluate(test,rule,forced=True)
        need(len(cases)==6*len(test) and len(forced)==2*len(test))
        counts=summarize(cases)
        paths[name]=cases
        base[name]=dict(answers=counts["all"]["points"]/2,papers=len(test)*6,
                        actions=counts,common=summarize(forced))
    contrasts={}
    for name in paths:
        for vs in (["g0",name.replace("linked","rotated")] if name.endswith("_linked") else ["g0"]):
            if name==vs:
                continue
            paired=list(zip(paths[name],paths[vs],strict=True))
            need(all(x[:3]==y[:3] for x,y in paired))
            delta=Counter()
            for x,y in paired:
                delta[x[0]]+=x[6]-y[6]
            total=sum(delta.values())
            need(len(delta)==len(test) and total==2*(base[name]["answers"]-base[vs]["answers"]))
            contrasts[name+"-vs-"+vs]=dict(per100=100*total/(12*len(test)),
                changed_actions=sum(x[4]!=y[4] for x,y in paired),
                changed_method=sum(x[3]!=y[3] for x,y in paired),
                changed_points=sum(x[6]!=y[6] for x,y in paired),
                tied_contribution=sum(x[6]-y[6] for x,y in paired if x[5].startswith("tied_"))/2,
                gains=sum(v>0 for v in delta.values()),losses=sum(v<0 for v in delta.values()),
                ties=sum(v==0 for v in delta.values()))
    return dict(results=base,contrasts=contrasts)
