"""Check all four adjacent changes and reversal on the same paired opportunities."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path

from scripts.evidence_lab import (
    check_operator_bootstrap as independent,
    evaluate_operator_supervision as previous,
    operator_bootstrap as statistics,
    operator_no_reversal,
)

run,primary=previous.run,previous.primary
BASE=run.BASE/"durability"


def record(name,value,create):
    run.verify(BASE/(name+".json"),run.serial(value),create=create)


def methods():
    files=[Path(p.__file__) for p in (statistics,operator_no_reversal,independent)]
    files.extend([Path(__file__), BASE/"PROTOCOL.md",BASE/"tables.py",previous.BASE/"methods.json"])
    return {**previous.methods(), **primary.files(files)}


def seal():
    previous.extension.closed()
    run.check(not (BASE/"methods.json").exists(),"Already sealed")
    record("methods",dict(files=methods(),utc=datetime.now(timezone.utc).isoformat()),True)


def frozen(create):
    if create:
        previous.forks.unexposed()
        run.check(not (BASE/"frozen.json").exists(),"Already frozen")
    previous.frozen(False)
    run.check(methods()==run.read(BASE/"methods.json")["files"],"Altered statistical method")
    record("frozen",primary.files([BASE/"methods.json",previous.BASE/"frozen.json"]),create)


def one(levels,without=None,draws=statistics.DRAWS):
    columns,unit=statistics.contrasts(levels,without)
    result=statistics.bootstrap(columns,unit,draws)
    verified=independent.verify(columns,unit,result,draws)
    return dict(contrasts=result,checks=verified,criteria=statistics.decisions(result))


def evaluate(create=False):
    frozen(False)
    run.check(not create or not (BASE/"evaluation.json").exists(),"Already evaluated")
    files=[*previous.parents(),previous.BASE/"frozen.json",previous.BASE/"summary.json"]
    for dataset in previous.CORPORA:
        files.extend(previous.BASE/f"{dataset}_{k}.json" for k in ("losses","actions","choices"))
    run.check(primary.files(files)==run.read(previous.BASE/"evaluation.json"),"Altered supervisor records")
    results={}
    for dataset in previous.CORPORA:
        src=primary.BASE if dataset=="topics" else previous.extension.BASE
        offers=run.read(previous.forks.BASE/"losses.json" if dataset=="topics" else src/"fork_losses.json")
        levels=run.read(previous.BASE/f"{dataset}_losses.json")
        choices=run.read(previous.BASE/f"{dataset}_choices.json")
        delta=operator_no_reversal.contrast(offers,choices,levels)
        record(dataset+"_withdrawal",delta,create)
        rank=one(run.read(src/"losses.json"))
        print(dataset,"ranking",rank["criteria"],flush=True)
        gate=one(levels,delta)
        print(dataset,"supervision",gate["criteria"],flush=True)
        results[dataset]=dict(ranking=rank,supervision=gate)
    run.check(sum(len(a["contrasts"]) for v in results.values() for a in v.values())==46,"Missing contrasts")
    record("summary",results,create)
    frozen(False)
    receipt=primary.files([previous.BASE/"evaluation.json",BASE/"summary.json",BASE/"frozen.json",
                           *(BASE/(k+"_withdrawal.json") for k in results)])
    record("evaluation",receipt,create)
    print("Adjacent gains",run.digest(BASE/"evaluation.json"))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    opt=parser.add_mutually_exclusive_group()
    opt.add_argument("--seal",action="store_true")
    opt.add_argument("--freeze",action="store_true")
    opt.add_argument("--open",action="store_true")
    args=parser.parse_args()
    if args.seal:
        seal()
    elif args.freeze:
        frozen(True)
    else:
        evaluate(args.open)
