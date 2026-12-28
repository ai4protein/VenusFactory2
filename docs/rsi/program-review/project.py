"""Separate training, shared program fitting, writing waves and sealed evaluation."""
import json
import sys

import sample
from sample import HERE, digest, hashed, need, pack, save
from project_panel import _logistic, predict


PANEL=HERE/"development.json"
FLOW=HERE/"flow.json"
LOCKED=sample.CACHE.parent/"program-review-held.json"


def build(data,training,journals):
    full=sorted((j for j,q in journals.items() if len(q)>=20),key=lambda j:hashed("judge-order/"+j))
    keys=set(training).union(*(set(journals[j][:20]) for j in full))
    need(len(keys)==len(training)+20*len(full) and training)
    values={}
    days={}
    for item,projection in data:
        i=item["i"]
        if i not in keys:
            continue
        need(i not in values and item["ok"] and len(projection)==2)
        words,flags=projection
        need(words and sorted(set(words))==words)
        need(len(flags)==2 and all(type(x) is int and x in (0,1) for x in flags))
        values[i]=projection
        days[i]=item["p"]
    need(set(values)==keys)
    counts=[sum(values[i][1][k] for i in training) for k in range(2)]
    need(all(0<n<len(training) for n in counts))
    prior=[round(1000000*n/len(training)) for n in counts]
    models=[_logistic([([values[i][0]],values[i][1][k]) for i in training]) for k in range(2)]
    support=[]
    groups=[[] for _ in range(8)]
    pivot=len(full)//5
    ties=[0]*4
    strict=0
    for n,j in enumerate(full):
        ids=journals[j][:20]
        flags=[days[ids[i]]==days[ids[i+1]] for i in (3,7,11,15)]
        ties=[x+y for x,y in zip(ties,flags,strict=True)]
        strict+=int(not any(flags))
        journal=[[[predict(model,values[i][0]) for i in ids],[values[i][1][k] for i in ids]]
                 for k,model in enumerate(models)]
        if n<pivot:
            support.append(journal)
        else:
            groups[(n-pivot)%8].append(journal)
    panel=dict(prior=prior,support=support,waves=groups[:4])
    held=groups[4:]
    from check_projection import check
    check(data,training,journals,panel,held)
    flow=dict(training=len(training),eligible=len(full),groups=len(journals),ties=ties,strict=strict,
              support=len(support),sizes=list(map(len,groups)),panel=digest(pack(panel)),
              held=digest(pack(held)))
    return panel,held,flow


def load():
    raw=PANEL.read_bytes()
    need(digest(raw)==json.loads(FLOW.read_bytes())["panel"])
    return json.loads(raw)


if __name__=="__main__":
    need(sys.argv[1:]==["--allocate"])
    need(not (PANEL.exists() or FLOW.exists() or LOCKED.exists()))
    panel,held,flow=build(*sample.retrieve())
    need(save(LOCKED,held)==flow["held"])
    need(save(PANEL,panel)==flow["panel"])
    save(FLOW,flow)
    print(flow)
