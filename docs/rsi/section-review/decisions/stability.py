"""Recount whole-cluster contrasts and display how the advantage changes across updates."""
from collections import Counter
from random import Random
import json
import sys

from portable import ROOT,digest,need,restore,reconstruct,pack
from independent import LABELS,simulate


def margins(groups,rows,report,paths,draws=20000):
    # Use the alternative simulation for each entire journal, then resample its component.
    parts={}
    totals=[]
    for cluster,journal in zip(groups,rows,strict=True):
        raw=[]
        for checkpoint in LABELS:
            rules=[line[checkpoint] for line in paths]
            result,_=simulate([journal],rules)
            raw.append(result["raw"])
        totals.append(raw)
        parts.setdefault(cluster,[]).append(raw)
    n=len(groups)
    for k,s in zip(LABELS,map(sum,zip(*totals)),strict=True):
        need(s==report["tables"][k]["raw"])
    blocks=[(len(block),tuple(map(sum,zip(*block)))) for block in parts.values()]

    def calc(v,m):
        start,l1,r1,l2,r2,l3,r3=v
        f=100/(72*m)
        # Last minus first gain in the linked-minus-rotated difference.
        # With four evenly spaced checkpoints, the middle increment cancels.
        gaps=[l1-r1,l2-r2,l3-r3]
        a,b,c=gaps
        return dict(g3_vs_g0=f*(l3-start),g3_vs_rotated=f*c,
                    differential_slope=f*(-a+b+3*c)/10,
                    first=f*a,second=f*(b-a),third=f*(c-b),
                    third_minus_first=f*(c-b-a))

    observed=calc(list(map(sum,zip(*totals))),n)
    report_check=report["contrasts"]
    need(abs(observed["differential_slope"]-report_check["linked_slope"]["per100"]
             +report_check["rotated_slope"]["per100"])<1e-10)
    results={k:dict(estimate=q,ci=None) for k,q in observed.items()}
    m=len(blocks)
    if m>=2:
        rng=Random(70913)
        trials={k:[] for k in observed}
        for _ in range(draws):
            weights=Counter(rng.randrange(m) for j in range(m))
            sums=[0]*7
            size=0
            for j,times in weights.items():
                number,means=blocks[j]
                size+=number*times
                for pos,v in enumerate(means):
                    sums[pos]+=v*times
            for k,v in calc(sums,size).items():
                trials[k].append(v)
        for k,b in trials.items():
            b.sort()
            results[k]["ci"]=[b[(draws-1)//40],b[draws-1-draws//40]]
    for k in ("g3_vs_g0","g3_vs_rotated"):
        need(abs(report_check[k]["per100"]-observed[k])<1e-10)
        if m>=2:
            need(all(abs(x-y)<1e-10 for x,y in zip(report_check[k]["ci"],results[k]["ci"],strict=True)))
    return results


def main():
    data=json.loads((ROOT/"study.json").read_bytes())
    blocks=[restore(b) for b in data["panels"]]
    paths=reconstruct(blocks[:3],data["revisions"])["trajectories"]
    groups,rows=blocks[3]
    report=json.loads((ROOT/"analysis.json").read_bytes())["tables"]["primary"]
    intervals=margins(groups,rows,report,paths)
    for k,v in intervals.items():
        print(k,v)
    print(digest(pack(intervals)))


if __name__=="__main__":
    main()
