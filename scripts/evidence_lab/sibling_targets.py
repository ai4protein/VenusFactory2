"""Apply each frozen supervisor to the same development proposals and evidence."""
from __future__ import annotations

import argparse
from pathlib import Path
import numpy as np

from scripts.evidence_lab import (
    run_sibling as run, sibling_panels, sibling_prompt, check_sibling_targets, sibling_scores,
)
from agent.scientist.evidence_lab import sibling as policy

BASE=run.BASE
PATHS=range(1,13)
EQUAL={"trial":[1,1,0,0,0,0],"keep":[1,1,1,0,0,0,0]}
BENCHMARKS=("g1","g3","sham","accept","original","fixed","equal")


def offers(ledger, path, unique):
    seen=set()
    targets=[]
    for g in range(1,5):
        for arm in sibling_prompt.ARMS:
            event=ledger["histories"][f"{path}-{arm}"][g]
            if not unique or event["slot"] not in seen:
                targets.append(event)
            seen.add(event["slot"])
    return targets


def assess_target(ledger, target, rows, unit, unique):
    changes=offers(ledger,target,unique)
    evidence=np.asarray([[20*sum(e["diff"][:2]),*e["diff"][2:]] for e in changes],dtype=np.int64)
    differences=[]
    for entry in changes:
        parent=entry["parent"]
        revised=entry["proposal"] or parent
        credit=policy.gains(rows,policy.decide(revised,rows))
        old=policy.gains(rows,policy.decide(parent,rows))
        differences.append((credit-old).sum(axis=1))
    delta=np.asarray(differences,dtype=np.int64)
    # The diagonal is excluded from all estimates and only used for array alignment.
    judges={f"g{g}":sibling_scores.rules(ledger,"true",g,False) for g in range(1,6)}
    judges.update(sham=sibling_scores.rules(ledger,"sham",5,False),
                  fixed=[policy.FIXED]*12,equal=[EQUAL]*12)
    actions={k:sibling_scores.programs(specs,evidence) for k,specs in judges.items()}
    actions["accept"]=np.full((12,len(changes)),2,dtype=np.int64)
    actions["refuse"]=np.zeros_like(actions["accept"])
    original=[0 if e["action"]=="failed" else policy.LABELS.index(e["action"]) for e in changes]
    actions["original"]=np.broadcast_to(np.array(original),(12,len(changes)))
    old=actions["g1"]==2
    new=actions["g5"]==2
    added=new & ~old
    dropped=old & ~new
    scores={k:(v==2)@delta for k,v in actions.items()}
    events=dict(rescued=added@np.maximum(0,delta),lost=dropped@np.maximum(0,delta),
                avoided=dropped@np.maximum(0,-delta),introduced=added@np.maximum(0,-delta))
    run.check(np.array_equal(scores["g5"]-scores["g1"],events["rescued"]-events["lost"]
                             +events["avoided"]-events["introduced"]),"Collateral accounting")
    counters={}
    for k,x in actions.items():
        # Counts include ties. Exclude the target itself as judge.
        used=np.delete(x,target-1,axis=0)
        counts=np.bincount(used.ravel(),minlength=3)
        terminal=np.stack([((used==i)@(delta>0 if i!=2 else delta<0).astype(np.int64)).sum()
                           for i in range(3)])
        ties=np.stack([((used==i)@(delta==0).astype(np.int64)).sum() for i in range(3)])
        counters[k]=dict(actions=counts.tolist(),mistakes=terminal.tolist(),ties=ties.tolist())
    changed=np.delete(old,target-1,axis=0)
    current=np.delete(actions["g5"],target-1,axis=0)
    reversals=[int(((changed&(current==i))@(delta<0).astype(np.int64)).sum()) for i in range(3)]
    den=4*unit*48*len(changes)
    return {k:v/den for k,v in {**scores,**events}.items()},len(changes),counters,reversals


def report(ledger, rows, unit, unique):
    targets=[assess_target(ledger,t,rows,unit,unique) for t in PATHS]
    values={k:np.stack([rec[0][k] for rec in targets],axis=1) for k in targets[0][0]}
    mask=~np.eye(12,dtype=bool)
    avg={k:float(x[mask].mean()) for k,x in values.items()}
    events={k:avg.pop(k) for k in ("rescued","lost","avoided","introduced")}
    difference=values["g5"]-values["g1"]
    observations=[]
    for j in range(12):
        allowed=mask.copy()
        allowed[:,j]=False
        observations.append(float(np.mean([difference[p,allowed[p]].mean() for p in range(12)])))
    deletion={"target":[min(observations),max(observations)]}
    for name,axis in (("judge",0),("packet",2)):
        v=[float(np.delete(difference[mask].reshape(12,11,-1),j,axis=axis).mean())
           for j in range(difference.shape[axis])]
        deletion[name]=[min(v),max(v)]
    counters={k:{field:np.sum([t[2][k][field] for t in targets],axis=0).tolist()
                 for field in ("actions","mistakes","ties")} for k in avg}
    return dict(n=sum(t[1] for t in targets),scores=avg,events=events,deletion=deletion,
                target_counts=[t[1] for t in targets],counts=counters,
                harmful_g1_acceptances_by_g5_action=np.sum([t[3] for t in targets],axis=0).tolist())


def assess(ledger, rows, unit):
    result={k:report(ledger,rows,unit,k=="unique") for k in ("logical","unique")}
    result["verification"]=check_sibling_targets.verify(ledger,rows,unit,result)
    passes=[]
    for key in ("logical","unique"):
        scores=result[key]["scores"]
        passes.append(scores["g5"]>max([0]+[scores[k] for k in BENCHMARKS]))
    result["promising"]=all(passes) and all(r[0]>0 for r in result["logical"]["deletion"].values())
    return result


def source_digests():
    paths=[BASE/"TARGETS.md",BASE/"analysis.json",Path(__file__),
           Path(check_sibling_targets.__file__)]
    return {p.relative_to(run.ROOT).as_posix():run.digest(p) for p in paths}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    cmd=parser.add_mutually_exclusive_group()
    cmd.add_argument("--lock",action="store_true")
    cmd.add_argument("--score",action="store_true")
    args=parser.parse_args()
    if args.lock:
        run.check(not (BASE/"sealed.json").exists(),"Change collection already closed")
        run.save(BASE/"targets_plan.json",dict(at=run.runner.utc(),files=source_digests()))
        print("Same-target plan",run.digest(BASE/"targets_plan.json"))
        return
    from scripts.evidence_lab import evaluate_sibling as primary
    primary.verify_freeze()
    run.check(source_digests()==run.read(BASE/"targets_plan.json")["files"],"Changed target study")
    run.check(run.read(BASE/"assessment.json")["summary.json"]==run.digest(BASE/"summary.json"),
              "Run and verify main assessment first")
    ledger=run.collect()
    tables={k:assess(ledger,rows,sibling_panels.UNITS[k])
            for k,rows in sibling_panels.assessments().items()}
    run.preserve(BASE/"targets.json",tables,args.score)
    print("Common targets",run.digest(BASE/"targets.json"),{k:v["promising"] for k,v in tables.items()})


if __name__=="__main__":
    main()
