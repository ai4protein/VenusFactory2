"""Fit word forecasts and release anonymous folds only after the search closes."""
from math import exp
import sys

from intake import HERE, digest, hashed, need, pack, save
from multiple import retrieve
sys.path.insert(0,str(HERE.parent/"revision-calibration"))
from title_models import _logistic, _dot, _norm
sys.path.pop(0)


def predict(model, words):
    slopes, intercept = model
    margin = intercept + _dot(slopes,words)*_norm(words)
    tail = exp(-abs(margin))
    return round(1000000*(1 if margin>=0 else tail)/(1+tail))


def build(data, train, groups):
    selected = set(train).union(*(set(g) for g in groups.values()))
    need(len(selected)==len(train)+sum(map(len,groups.values())))
    learning = set(train)
    by_key = {}
    dates = {}
    for row,payload in data:
        i = row["i"]
        if i not in selected:
            continue
        need(i not in by_key and type(payload) in (tuple,list) and len(payload)==2)
        x,y = payload
        need(type(x) is list and all(type(v) is int and 0<=v<2**32 for v in x))
        need(x==sorted(set(x)) and x and type(y) is list)
        need(len(y)==(3 if i in learning else 2) and all(type(k) is int and k in (0,1) for k in y))
        by_key[i] = (x,y)
        dates[i] = row["p"]
    need(by_key.keys()==selected and learning)
    counts = [sum(by_key[i][1][k] for i in train) for k in range(2)]
    need(all(0<n<len(train) for n in counts))
    prior = [round(1000000*n/len(train)) for n in counts]
    models = [_logistic([([by_key[i][0]],by_key[i][1][k]) for i in train]) for k in range(2)]
    complete = sorted((j for j,g in groups.items() if len(g)>=16),
                      key=lambda j:hashed("adapt-wave/"+j))
    ties = [0,0,0]
    strict = 0
    waves = [[] for _ in range(4)]
    positive = [[0]*4 for _ in range(2)]
    for index,j in enumerate(complete):
        sample = groups[j][:16]
        crossing = [dates[sample[i]]==dates[sample[i+1]] for i in (3,7,11)]
        strict += int(not any(crossing))
        ties = [a+int(b) for a,b in zip(ties,crossing,strict=True)]
        article_group = []
        for k,model in enumerate(models):
            predictions = [predict(model,by_key[i][0]) for i in sample]
            labels = [by_key[i][1][k] for i in sample]
            for stage in range(4):
                positive[k][stage] += sum(labels[stage*4:stage*4+4])
            article_group.append([predictions,labels])
        waves[index%4].append(article_group)
    panel = dict(prior=prior,waves=waves)
    flow = dict(articles=len(data),training=len(train),positive_train=counts,
                groups=len(groups),available=sum(map(len,groups.values())),eligible=len(complete),
                ties=ties,strict=strict,positive=positive,waves=list(map(len,waves)),
                panel=digest(pack(panel)))
    return panel,flow


if __name__=="__main__":
    need(sys.argv[1:]==["--project"])
    from check_forecast import check
    clean,train,dev = retrieve()
    panel,flow = build(clean,train,dev)
    check(clean,train,dev,panel)
    save(HERE/"development.json",panel)
    save(HERE/"flow.json",flow)
    print(pack(flow).decode())
