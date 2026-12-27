"""Post hoc. No coefficient selection, model calls or new tests."""
from collections import Counter
from pathlib import Path
from random import Random
import json
from selector import need,digest,SOURCE,wire,events,points,source
from verify import decode

def analyze(rows,before,after):
    stats=Counter()
    differences=[]
    for row in rows:
        delta=0
        for initial in (0,1):
            left=events(row,before,initial)
            right=events(row,after,initial)
            prev_same=True
            for (i,z,act,k),(j,y,a2,k2) in zip(left,right,strict=True):
                need(i==j)
                old,alt=row[i-1]
                tie=points(old)==points(alt)
                informative=tie and old[3]!=alt[3]
                if informative:
                    need(z==int(old[3]<alt[3]) and y==1-z)
                if not tie:
                    need(z==y)
                gain=points(row[i][y])-points(row[i][z])
                cause="tie_proxy" if informative else "tie_both" if tie else "strict"
                stats["opportunities",cause]+=1
                stats["changed_method",cause]+=int(z!=y)
                stats["changed_action",cause]+=int(act!=a2)
                stats["improved",cause]+=int(gain>0)
                stats["worsened",cause]+=int(gain<0)
                stats["net",cause]+=gain
                stats["net",str(i)]+=gain
                stats["same_prefix",cause]+=int(prev_same and z!=y)
                prev_same=(z==y)
                delta+=gain
        differences.append(delta/2)
    return dict(n=len(rows),changes={k:{m:stats[m,k] for m in ("opportunities","changed_method",
        "changed_action","improved","worsened","net","same_prefix")} for k in ("tie_proxy","tie_both","strict")},
        by_window=[stats["net",str(i)]/2 for i in (1,2,3)],net=sum(differences),
        better=sum(v>0 for v in differences),worse=sum(v<0 for v in differences),same=differences.count(0))


def main():
    raw=source()
    need(digest(raw)==SOURCE)
    panel=json.loads(raw)["values"]
    Random(27831).shuffle(panel)
    bounds=[0,27,54,80,115]
    rows=[[tuple(w["by_method"][1:3]) for w in group] for group in panel]
    rules=json.loads(Path("coefficients.json").read_bytes())
    before=decode(rules["g2_linked"])
    after=decode(rules["g3_linked"])
    need(before.count("-80pto")==1 and before.replace("-80pto","+80pto")==after)
    results=[analyze(rows[i:j],before,after) for i,j in zip(bounds,bounds[1:])]
    for label,v in zip(("batch1","batch2","batch3","diagnostic"),results,strict=True):
        print(label,v["net"],v["by_window"],v["better"],v["worse"],v["same"],v["changes"]["tie_proxy"])
    print(json.dumps(results[-1],sort_keys=True))
    need(digest(wire(results))=="98294ab1a1f0f2cc61fd3ca3c7d85abdace8c54439ec5c69aef2ba7b33990d81")
    print(digest(wire(results)))


if __name__=="__main__":
    main()
