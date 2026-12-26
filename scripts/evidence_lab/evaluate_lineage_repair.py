"""Post hoc chronological development check on the unchanged offer history."""
import argparse
from collections import Counter
from pathlib import Path

from scripts.evidence_lab import (
    run_lineage as run, lineage_tables as tables, lineage_trace as trace,
    check_lineage_repair as independent, check_lineage,
)
from agent.scientist.evidence_lab import lineage_repair as repair


BASE=run.BASE
SCALE=2*16*run.TRADE*100
KINDS=("recorded","fixed","matched","rotated")


def specification():
    source=[Path(__file__),Path(independent.__file__),Path(repair.__file__),
            BASE/"repair/README.md",BASE/"methods.json",BASE/"slots.json",Path(tables.__file__)]
    return {p.relative_to(run.ROOT).as_posix():run.digest(p) for p in source}


def seal():
    tables.study.quiet()
    run.check(not (BASE/"frozen.json").exists(),"Collection closed")
    run.check(not any((BASE/"calls").glob("g5-*")),"Fifth generation already in progress")
    tables.study.record("methods",tables.study.methods(),False)
    print("Development diagnostic",tables.study.record("repair/methods",specification(),True))


def observation(event):
    return tuple(batch["saving"] for batch in event["scores"])


def alternatives(current, earlier):
    observed=[observation(e) for e in earlier if not e["error"]]
    reordered=[(a,b,observed[(i+1)%len(observed)][2]) for i,(a,b,_) in enumerate(observed)]
    gates={"recorded":current,"fixed":run.policy.BASE_GATE}
    for key,cases in (("matched",observed),("rotated",reordered)):
        gates[key]=repair.propose(current,cases)
        run.check(gates[key]==independent.propose(current,cases),"Proposal mismatch")
    return gates,observed


def projected(path,history,g):
    run.check(g in (4,5),"Only subsequent decisions")
    # The actual gate is part of the inherited state. No part of the
    # current assessment is read before producing both alternative gates.
    inherited=history[g-2]["retained"]["gate"]
    gates,training=alternatives(inherited,history[1:g-1])
    event=history[g-1]
    run.check(event["gate"]==inherited,"Changed acting rule")
    a,b,c=observation(event)
    rewards=dict(R=0,W=sum(b),A=sum(b)+sum(c))
    best=max(rewards.values())
    missing=bool(event["error"])
    recorded=event["action"]
    run.check(recorded==("failed" if missing else run.policy.gate(inherited,a,b)),"Recorded decision")
    rows=[]
    opportunity=trace.changed(event,"search")
    for key,gate in gates.items():
        earlier_gain=sum(repair.earnings(gate,case)-repair.earnings(inherited,case) for case in training)
        action=run.policy.gate(gate,a,b)
        run.check(action==check_lineage.gate(gate,a,b),"Evaluation mismatch")
        if missing:
            run.check(not any(a+b+c) and not opportunity,"Missing offer should tie")
        outcome=rewards[action]
        rows.append(dict(path=path,generation=g,history=len(training),rule=key,
                         u=gate[0],w=gate[1],v=gate[2],changed_gate=int(gate!=inherited),
                         earlier_saving_pp=earlier_gain/(SCALE*len(training)) if training else None,
                         observed=recorded,action="failed" if missing else action,
                         valid=int(not missing),changed_action=int(not missing and action!=recorded),
                         changed_inheritance=int(opportunity and (action=="A")!=(recorded=="A")),
                         terminal_error=int(sum(c)<0 if action=="A" else sum(c)>0),
                         trial_sum=sum(b),terminal_sum=sum(c),
                         trial_pp=(sum(b) if action!="R" else 0)*2/SCALE,
                         final_pp=(sum(c) if action=="A" else 0)*2/SCALE,
                         regret_pp=(best-outcome)/SCALE, saving=outcome-rewards.get(recorded,0),
                         saving_pp=(outcome-rewards.get(recorded,0))/SCALE))
    return rows


def summarize(rows):
    output={}
    for g in (4,5):
        items={}
        for key in KINDS:
            data=[r for r in rows if r["rule"]==key and r["generation"]==g]
            run.check(sorted(r["path"] for r in data)==list(run.PATHS),"Path coverage")
            stats={}
            for label in ("R","W","A","failed"):
                subset=[r for r in data if r["action"]==label]
                stats[label]=dict(n=len(subset),terminal_errors=sum(r["terminal_error"] for r in subset),
                    regret_contribution=sum(r["regret_pp"] for r in subset)/12,
                    savings_contribution=sum(r["saving"] for r in subset)/(SCALE*12))
            items[key]=dict(branches=stats,changes=sum(r["changed_action"] for r in data),
                history_lengths=dict(Counter(str(r["history"]) for r in data)),
                different_rule=sum(r["changed_gate"] for r in data),
                different_inheritance=sum(r["changed_inheritance"] for r in data),
                savings_pp=sum(r["saving"] for r in data)/(SCALE*12),
                regret_pp=sum(r["regret_pp"] for r in data)/12,
                better=sum(r["saving"]>0 for r in data),worse=sum(r["saving"]<0 for r in data),
                tied=sum(r["saving"]==0 for r in data))
        output[str(g)]=items
    return output


def assess(create=False):
    tables.study.record("repair/methods",specification(),False)
    run.check(run.read(BASE/"frozen.json")["calls"]==run.digest(BASE/"locked.json"),"Call manifest")
    run.check(run.read(BASE/"locked.json")["decisions.json"]==run.digest(BASE/"decisions.json"),"Ledger")
    histories=run.read(BASE/"decisions.json")["histories"]
    rows=[r for p in run.PATHS for g in (4,5) for r in projected(p,histories[str(p)+"-adaptive"],g)]
    folder=BASE/"repair"/"tables"
    tables.export({"choices":rows},folder,create)
    result=dict(summary=summarize(rows),rows=run.digest(folder/"choices.csv"),
                lock=run.digest(BASE/"frozen.json"),methods=run.digest(BASE/"repair/methods.json"))
    print("Checked one-step alternatives",tables.study.record("repair/results",result,create))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group()
    group.add_argument("--seal",action="store_true")
    group.add_argument("--write",action="store_true")
    args=parser.parse_args()
    if args.seal:
        seal()
    else:
        assess(args.write)
