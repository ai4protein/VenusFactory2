"""Compare every diagnostic decision with the sign of the cross-fitted historical mean."""
from itertools import permutations
from statistics import mean
from collections import Counter
import json
import bridge


def summary(matrix, omit=None):
    blocks = [i for i in range(20) if i!=omit]
    rankings = Counter()
    choices = Counter()
    benefits = []
    for j in blocks:
        totals = {k:sum(v for r,v in enumerate(seq) if r//3 in blocks and r//3!=j)
                  for k,seq in matrix.items()}
        rankings[tuple(sorted(totals, key=totals.get))] += 1
        for a,b in permutations(matrix, 2):
            H = totals[a]-totals[b]
            x,y,z = [matrix[a][r]-matrix[b][r] for r in range(3*j,3*j+3)]
            initial = bridge.action(x,y)
            hist = bridge.action(x+H,y)
            fixed = "accept" if H>0 else "reject"
            choices[hist]+=1
            choices["different"]+=int(hist!=fixed)
            values = {"reject":0,"accept":y+z,"rollback":y}
            benefits.append([values[hist]-values[k] for k in (initial,fixed)])
    avg = [mean(seq)/(2*10**11) for seq in zip(*benefits)]
    return dict(actions=choices,n=len(benefits),orders={" ".join(k):n for k,n in rankings.items()},
                vs_initial=avg[0],vs_sign=avg[1])


def run(costs):
    result={}
    for code, data in [("full",costs),("restricted",{k:v for k,v in costs.items() if k!="prior"})]:
        result[code]=summary(data)
        rng = [summary(data,omit=i)["vs_initial"] for i in range(20)]
        result[code]["refit_deletion"]=[min(rng),max(rng)]
    return result


if __name__=="__main__":
    data=bridge.payload("corrected.json","c46488eb9f9c519408fdbde701f5bd730539f468e603a22452f860f89bd85bf7")
    print(json.dumps(run(data["panel"]),sort_keys=True,indent=2))
