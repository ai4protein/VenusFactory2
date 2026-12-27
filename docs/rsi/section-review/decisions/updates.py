"""Post hoc description of unchanged rules and available feedback, without refitting."""
import json
from collections import Counter
import gate
from portable import ROOT,digest,pack,reconstruct,restore


def support(rows):
    n=len(rows)*3
    ties=[sum(p[t][0][0]==p[t][1][0] for row in rows for p in row) for t in (0,1,2)]
    return dict(journals=len(rows),units=n,ties_by_window=ties)


def summarize(data):
    blocks=[restore(b) for b in data["panels"]]
    paths=reconstruct(blocks[:3],data["revisions"])["trajectories"]
    result=dict(support=[support(rows) for _,rows in blocks],steps={})
    for g,(groups,block) in enumerate(blocks[:3],1):
        for arm in ("linked","rotated"):
            previous="g0" if g==1 else "g"+str(g-1)+"_"+arm
            current="g"+str(g)+"_"+arm
            edits=[sum(line[previous][i]!=line[current][i] for line in paths) for i in (0,1)]
            counts={act:dict(total=0,better=0,worse=0,tie=0,net=0) for act in gate.ACTIONS}
            for line in paths:
                for *_,action,why,pts,gap in gate.events(block,line[previous],arm=="rotated"):
                    if action is not None:
                        item=counts[action]
                        item["total"]+=1
                        item["better" if gap>0 else "worse" if gap<0 else "tie"]+=1
                        item["net"]+=gap
            result["steps"][current]=dict(edited_functions=edits,prior_feedback=counts,
                    largest_component=max(Counter(groups).values()),
                    distinct_rules=len({tuple(line[current]) for line in paths}))
    return result


if __name__=="__main__":
    obj=json.loads((ROOT/"study.json").read_bytes())
    findings=summarize(obj)
    print(findings["support"])
    for k,v in findings["steps"].items():
        print(k,v["edited_functions"],v["distinct_rules"],v["largest_component"])
    print(findings["steps"]["g3_linked"]["prior_feedback"])
    print(digest(pack(findings)))
