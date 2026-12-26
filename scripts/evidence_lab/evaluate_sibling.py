"""Freeze the historical assessment and reproduce a completed five-step study."""
from __future__ import annotations

import argparse
from pathlib import Path

from scripts.evidence_lab import (
    check_sibling, check_sibling_transfer, run_sibling as run,
    sibling_bootstrap, sibling_scores, sibling_panels,
)

BASE = run.BASE
ROOT = run.ROOT


def sources():
    files = [Path(module.__file__) for module in
             (check_sibling, check_sibling_transfer, sibling_bootstrap, sibling_scores)]
    files += [Path(__file__), BASE/"plan.json", BASE/"ASSESSMENT.md"]
    for sub, names in [
        ("lineage-study", ("panel","2021_rank","2020_rank")),
        ("feedback-operator", ("panel",)),
        ("feedback-operator/replication", ("panel",)),
    ]:
        files += [BASE.parent/sub/(name+".json") for name in names]
    return {p.relative_to(ROOT).as_posix():run.digest(p) for p in files}


def lock():
    run.check(not any((BASE/f).exists() for f in ("analysis.json","sealed.json","ledger.json",
                                                   "summary.json","assessment.json")),
              "Assessment already frozen or collection closed")
    run.check(run.read(BASE/"plan.json")["sources"]==run.sources(),"Changed allocation")
    run.save(BASE/"analysis.json",dict(at=run.runner.utc(), inputs=sources()))
    print("Assessment frozen",run.digest(BASE/"analysis.json"))


def verify_freeze():
    bound = run.read(BASE/"analysis.json")
    run.check(bound["inputs"]==sources(),"Changed analysis")
    plan = run.read(BASE/"plan.json")
    run.check(plan["sources"]==run.sources(), "Changed acquisition")
    seal = run.read(BASE/"sealed.json")
    run.check(bound["at"]>=plan["at"] and all(run.digest(BASE/name)==value
              for name,value in seal.items() if name in {"ledger.json","plan.json"}), "Seal mismatch")
    run.check(all(name in seal for name in ("ledger.json","plan.json")),"Unsealed inputs")


def evaluate(create=False):
    verify_freeze()
    ledger = run.collect()
    data = sibling_panels.development()
    lineage = check_sibling.audit(ledger,data,sibling_panels.failures)
    run.check(sum(lineage["physical"])==len(ledger["usage"]), "Shared slot audit")
    run.preserve(BASE/"inheritance.json",lineage,create)
    transfer = sibling_panels.assessments()
    archived = {k:dict(shape=list(rows.shape),sha256=run.sha(rows.astype("<i8").tobytes()))
                for k,rows in transfer.items()}
    failed = sibling_panels.failures(5)
    run.check(int(failed.sum())==7 and all(not x[:,failed].any() for x in transfer.values()),
              "Unmatched missing proposal")
    summary, records = sibling_scores.assess(ledger,transfer)
    summary["sources"] = archived
    paths = ["analysis.json","sealed.json","inheritance.json","summary.json"]
    for key in sorted(records):
        name = key+".json"
        run.preserve(BASE/name,records[key],create)
        paths.append(name)
    run.preserve(BASE/"summary.json",summary,create)
    verify_freeze()
    run.preserve(BASE/"assessment.json",{p:run.digest(BASE/p) for p in paths},create)
    print("Reproduced",run.digest(BASE/"assessment.json"),summary["conclusions"])


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_mutually_exclusive_group()
    commands.add_argument("--lock",action="store_true")
    commands.add_argument("--score",action="store_true")
    args = parser.parse_args()
    if args.lock:
        lock()
    else:
        evaluate(args.score)
