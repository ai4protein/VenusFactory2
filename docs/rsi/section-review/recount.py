"""Recount with physical method identities, not controller state indices."""
from collections import Counter
from pathlib import Path
import json
import sys

from catalogue import need, sha, wire
from replay import verified


def hits(cell):
    return sum(cell[:2])


def sgn(x):
    return (x>0)-(x<0)


def signals(row,i,j):
    a=row["by_method"][i]
    b=row["by_method"][j]
    return hits(a)-hits(b),sgn(b[3]-a[3])


def history(directions,t,default):
    return next((z for z in reversed(directions[:t]) if z!=0),default)


def classify(old,new,origin):
    if old==origin:
        return "reject" if new==origin else "install"
    return "rollback" if new==origin else "retain"


def add(table,act,value):
    table[act,("harm","tie","benefit")[sgn(value)+1]]+=1


def check_table(actual,counts):
    keys={(act,res):v for act,values in actual.items() for res,v in values.items()}
    need(len(keys)==12 and counts==Counter(keys) and sum(counts.values())==sum(keys.values()))


def decompose(rows,record):
    left,right=[(55,65,75).index(x) for x in record["pair"]]
    observed={k:Counter() for k in ("stay","switch","direct","proxy")}
    forced={k:Counter() for k in ("direct","proxy")}
    wins=Counter()
    totals={k:[0,0,0] for k in observed}
    splits=Counter()
    oracle=journal_oracle=0
    for windows in rows:
        d,p=zip(*(signals(w,left,right) for w in windows))
        ds=tuple(map(sgn,d))
        wins["first"]+=int(1 in ds[1:])
        wins["second"]+=int(-1 in ds[1:])
        wins["both"]+=int({1,-1}<=set(ds[1:]))
        oracle+=sum(max(hits(w["by_method"][side]) for side in (left,right)) for w in windows[1:])
        journal_oracle+=max(sum(hits(w["by_method"][side]) for w in windows[1:]) for side in (left,right))
        saw=False
        for init in (-1,1):
            for t in (1,2,3):
                choices={}
                for rule,seq in (("stay",(init,)*3),("switch",(-init,)*3),("direct",ds),("proxy",p)):
                    old=history(seq,t-1,init)
                    choices[rule]=chosen=history(seq,t,init)
                    value=d[t]*chosen
                    action=classify(old,chosen,init)
                    add(observed[rule],action,value)
                    totals[rule][t-1]+=hits(windows[t]["by_method"][left if chosen>0 else right])
                    if rule in forced:
                        saw|=action=="rollback" and value!=0
                        if t==2:
                            forced_vote=seq[1] or -init
                            add(forced[rule],classify(-init,forced_vote,init),forced_vote*d[t])
                if ds[t-1]==p[t-1]==0:
                    sector="both_tied"
                elif not ds[t-1]:
                    sector="utility_tied"
                elif not p[t-1]:
                    sector="proxy_tied"
                else:
                    sector="agree" if ds[t-1]==p[t-1] else "oppose"
                gap=(choices["direct"]-choices["proxy"])*d[t]//2
                splits[sector,"decisions"]+=1
                splits[sector,"different"]+=int(choices["direct"]!=choices["proxy"])
                splits[sector,"strict"]+=int(gap!=0)
                splits[sector,"net"]+=gap
                splits[sector,"gross"]+=abs(gap)
        wins["strict_rollback"]+=int(saw)
    need(wins==Counter(record["journals"]))
    need(record["oracle"]==oracle and record["journal_fixed_oracle"]==journal_oracle)
    for name,v in totals.items():
        need([x/2 for x in v]==record["success_by_window"][name])
        check_table(record["actions"][name],observed[name])
    for name,v in forced.items():
        check_table(record["forced"][name],v)
    for periods,r in record["direct_minus_proxy"].items():
        gap=sum(totals["direct"][int(t)-1]-totals["proxy"][int(t)-1] for t in periods)
        need(abs(gap*25/(len(periods)*len(rows))-r["per100"])<1e-10)
    need(sum(v for (_,k),v in splits.items() if k=="net")==sum(totals["direct"])-sum(totals["proxy"]))
    need(sum(v for (_,k),v in splits.items() if k=="decisions")==len(rows)*6)
    return {k:{m:splits[k,m] for m in ("decisions","different","strict","net","gross")}
            for k in ("agree","oppose","utility_tied","proxy_tied","both_tied")}


def main(pin):
    need(len(pin)==64 and set(pin)<=set("0123456789abcdef"))
    data=Path("review-"+pin[:12]+".json").read_bytes()
    need(sha(data)==pin)
    record=json.loads(data)
    rows=verified(record["input"])
    need([item["pair"] for item in record["comparisons"]]==[[65,75],[55,65],[55,75]])
    result=[decompose(rows,review) for review in record["comparisons"]]
    print("Verified three pairs",len(rows),"journals")
    print(sha(wire(result)))
    print(json.dumps(result[0],sort_keys=True))


if __name__=="__main__":
    main(sys.argv[1])
