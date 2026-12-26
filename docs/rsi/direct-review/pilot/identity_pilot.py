"""Exposed calibration only. No access to 2022 or 2023 data or to model outputs."""
from collections import Counter, defaultdict
from statistics import mean, stdev
from math import sqrt
from pathlib import Path
import json
from attainable import order, ROOT


def retrieve(year):
    folder = {2024:"generator-inheritance", 2025:"trial-learning"}[year]
    rows = json.loads((ROOT/folder/"panel.json").read_bytes())["rows"]
    groups = []
    for row in rows:
        data = []
        for q, review in enumerate(row["reviews"]):
            for start in (0, 3, 6):
                pairs = order(year, row["topic"], q, start)
                for a,b in zip(pairs[::2],pairs[1::2]):
                    data.append((a,b,*(p[b]-p[a] for p in review[start:start+3])))
        assert len(data)==144
        groups.append(data)
    return groups


def fit(train):
    # Credit differences are signed. Both orientations refer to the same pair.
    advantage = Counter()
    opportunities = Counter()
    for group in train:
        for a,b,x,y,z in group:
            d=x+y+z
            for i,j,sign in ((b,a,1),(a,b,-1)):
                advantage[i]+=sign*d
                opportunities[i]+=3
                advantage[i,j]+=sign*d
                opportunities[i,j]+=3
    marginal = {i:advantage[i]/opportunities[i] for i in range(16)}
    return marginal,{k:advantage[k]/opportunities[k] for k in opportunities if isinstance(k,tuple)}


def assess(train, test):
    scores,pair=fit(train)
    rows=[]
    for group in test:
        totals=Counter()
        for a,b,x,y,z in group:
            prior=scores[b]-scores[a]
            avg=pair.get((b,a),0)
            decisions={"strict":(x>0,x+y>0), "ties":(x>=0,x+y>=0),
                       "always":(True,True),"never":(False,False)}
            for name,value in (("pair",avg),("identity",prior),("opposite",-prior)):
                decisions[name]=(value>0,value>0)
                decisions[name+"_ties"]=(x>0 or (x==0 and value>0),x+y>0 or (x+y==0 and value>0))
                for w in (1,2,4,8):
                    decisions[name+str(w)]=(x+w*value>0,x+y+w*value>0)
            for key,(admit,keep) in decisions.items():
                totals[key]+=max(0,y)+max(0,z)-admit*y-(admit and keep)*z
        rows.append({k:v/(200*len(group)) for k,v in totals.items()})
    estimates={}
    for k in rows[0]:
        paired=[r["ties"]-r[k] for r in rows]
        estimates[k]=dict(loss=mean(r[k] for r in rows),savings=mean(paired),
                          se=stdev(paired)/sqrt(len(paired)),groups=len(paired))
    return estimates


if __name__ == "__main__":
    panels={year:retrieve(year) for year in (2024,2025)}
    print(json.dumps({year:assess(panels[4049-year],panels[year]) for year in panels},indent=2))
