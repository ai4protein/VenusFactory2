"""Independent block pairing and leave-one-venue-out check of the featured rules."""
import json
from collections import Counter
from math import fsum

import check_support as scalar


def replay(rows, groups, learned):
    features = [scalar._features(row) for row in rows]
    columns = {k: [] for k in ("proposed","deployed","always","never_withdraw","hindsight_gate")}
    decisions = []
    counts = Counter()
    for excluded,group in enumerate(groups):
        other = groups[:excluded]+groups[excluded+1:]
        coef = scalar._fit(rows,features,other) if learned else (0.25,0.)
        sums = Counter()
        for i in group:
            edit = [scalar._edit(x,"regression" if learned else "quarter",coef) for x in features[i]]
            gains = [scalar._gain(half,edit) for half in rows[i][2:]]
            a,b,c = [sum(gains[j:j+2]) for j in (0,2,4)]
            choice = 0 if a <= 0 else 1 if a+b <= 0 else 2
            decisions.append(choice)
            counts[choice,"actions"] += 1
            counts[choice,"mistakes"] += int(c < 0 if choice==2 else c > 0)
            counts[choice,"ties"] += int(c == 0)
            sums.update(proposed=2*c, deployed=(0,b,b+c)[choice], always=b+c,
                        never_withdraw=(b+c)*(a>0),hindsight_gate=max(0,b,b+c))
        for k in columns:
            columns[k].append(sums[k]/(400000*len(group)))
    return decisions,counts,{k:fsum(v)/len(v) for k,v in columns.items()}


def verify(panel, report):
    groups = scalar._journals(panel["blocks"])
    quarter = []
    for name in scalar.PARENTS:
        for learned in (False,True):
            choices,counts,actual = replay(panel["statistics"][name],groups,learned)
            expected = report[name]["linear" if learned else "quarter"]
            for key,value in actual.items():
                scalar._require(abs(value-expected[key]) < 5.001e-7,"changed diagnostic "+key)
            for code,k in enumerate("RWA"):
                for item in ("actions","mistakes","ties"):
                    scalar._require(expected["costs"][k][item]==counts[code,item],"branch count")
            if not learned:
                quarter.append(choices)
    pair = Counter(zip(*quarter,strict=True))
    table = [[pair[i,j] for j in range(3)] for i in range(3)]
    scalar._require(table==[[39,4,15],[6,4,4],[13,6,51]],"table in article changed")
    return table


if __name__=="__main__":
    print(verify(*[json.loads((scalar.ROOT/file).read_bytes())
                   for file in ("development.json","diagnostic.json")]))
