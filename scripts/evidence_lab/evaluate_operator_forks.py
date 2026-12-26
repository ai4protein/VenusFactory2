"""Seal the randomized fork contrasts and reproduce them from document credits."""
from __future__ import annotations

import argparse
from pathlib import Path

from scripts.evidence_lab import (
    check_operator_forks as independent,
    evaluate_feedback_operator as primary,
    operator_fork_scores as scores,
    run_operator_forks as forks,
)

BASE = forks.BASE
check = forks.check


def methods():
    inputs = [Path(__file__),Path(scores.__file__),Path(independent.__file__),
              BASE/"plan.json",primary.BASE/"frozen.json"]
    return {**primary.methods(), **forks.sources(), **primary.files(inputs)}


def record(name, value, create):
    forks.verify(BASE/(name+".json"), forks.run.serial(value), create=create)


def seal():
    forks.unexposed()
    check(not (BASE/"methods.json").exists(),"Already sealed")
    forks.allocation()
    record("methods",methods(),True)


def freeze():
    forks.unexposed()
    check(not (BASE/"frozen.json").exists() and methods()==forks.read(BASE/"methods.json"),
          "Cannot freeze replies")
    forks.collect()
    record("frozen",primary.files([BASE/"methods.json",BASE/"locked.json"]),True)


def verify(data, adaptation, groups, losses, report):
    audit=independent.verify(data, adaptation, groups, losses)
    check(audit["groups"]==len(groups) and audit["verified_losses"]==300*len(groups)
          and set(audit["means"])==set(report["means"]) and
          set(audit["savings"])==set(report["contrasts"]) and
          all(abs(v-report["means"][k])<1e-10 for k,v in audit["means"].items()) and
          all(abs(v-report["contrasts"][k]["pp"])<1e-10 for k,v in audit["savings"].items()) and
          audit["deliveries"]=={k:r["success"] for k,r in report["delivery"].items()} and
          audit["complete_triples"]==len(report["complete"]) and
          audit["randomization"]==report["randomization"],"Independent checks failed")
    return audit


def evaluate(create=False):
    check(not create or not (BASE/"evaluation.json").exists(),"Already opened")
    record("frozen",primary.files([BASE/"methods.json",BASE/"locked.json"]),False)
    record("methods",methods(),False)
    refs=[primary.BASE/(n+".json") for n in ("frozen",*primary.OUTPUTS)]
    check(primary.files(refs)==primary.read("evaluation"),"Primary evidence changed")
    data=forks.collect()
    plan, adaptation, groups = forks.run.episodes.external(primary.read("panel")["rows"])
    summary=primary.read("summary")
    check(forks.run.serial(plan)==summary["plan"],"Different test groups")
    losses, report = scores.evaluate(data,adaptation,groups,summary["criteria"]["support"])
    checked=verify(data,adaptation,groups,losses,report)
    record("losses",losses,create)
    record("summary",dict(report,checks=checked),create)
    record("evaluation",primary.files([BASE/"frozen.json",BASE/"losses.json",BASE/"summary.json",
                                      primary.BASE/"evaluation.json"]),create)
    print("Forks",report["criteria"],forks.run.digest(BASE/"evaluation.json"))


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
        freeze()
    else:
        evaluate(args.open)
