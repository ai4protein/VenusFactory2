"""Seal the operator study and replay from source or from numerical credits."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path

from scripts.evidence_lab import (
    check_feedback_operator as independent,
    check_operator_panel,
    check_operator_statistics,
    operator_history,
    operator_panel,
    operator_permutations,
    operator_transfer as transfer,
    run_feedback_operator as run,
)


BASE, ROOT = run.BASE, run.ROOT
METHODS = ("check_feedback_operator", "operator_titles", "operator_panel",
           "check_operator_panel", "check_operator_statistics", "operator_transfer", "evaluate_feedback_operator",
           "attribution_corpus", "operator_history", "operator_permutations")
OUTPUTS = ("panel", "source_check", "losses", "components", "summary")


def put(name, obj, create):
    run.verify(BASE/(name+".json"), run.serial(obj), create=create)


def read(name):
    return run.read(BASE/(name+".json"))


def files(paths):
    return {p.relative_to(ROOT).as_posix(): run.digest(p) for p in paths}


def methods():
    paths = [Path(__file__).with_name(k+".py") for k in METHODS]
    paths += [BASE/"INVENTORY.md",BASE/"SENSITIVITY.md",BASE/"slots.json"]
    paths += sorted((BASE/"acquisition").iterdir())
    run.check((BASE/"acquisition/summary.json").is_file() and
              all(p.is_file() and not p.is_symlink() for p in paths), "Incomplete source inventory")
    return {**run.inputs(), **files(paths)}


def sources(cache):
    run.check(run.digest(cache/"upclass-titles-validation/post/summary.json") ==
              run.digest(BASE/"acquisition/summary.json"), "Changed source inventory")


def seal(cache):
    run.check(not any((BASE/(k+".json")).exists() for k in
                      ("inventory","methods","frozen","evaluation",*OUTPUTS)), "Already exposed")
    initial = methods()
    sources(cache)
    inventory = operator_panel.build(cache,score=False)
    run.check(inventory["groups"]>=300, "Insufficient support")
    run.check(initial==methods(), "Inputs changed")
    put("inventory",inventory,True)
    put("methods",dict(files=initial,inventory=run.digest(BASE/"inventory.json"),
                       utc=datetime.now(timezone.utc).isoformat()),True)
    print("Methods",run.digest(BASE/"methods.json"))


def prepare(create=False):
    if create:
        run.check(not any((BASE/(k+".json")).exists() for k in
                          ("frozen","evaluation",*OUTPUTS)), "Frozen or already open")
    hashes = methods()
    record = read("methods")
    run.check(hashes==record["files"] and run.digest(BASE/"inventory.json")==record["inventory"],
              "Methods changed")
    run.check((BASE/"locked.json").is_file(), "Incomplete development")
    ledger = run.collect()
    _,adaptation,blocks=run.episodes.development()
    review=independent.verify_development(ledger["histories"],adaptation,blocks)
    review["process"]=operator_history.audit(ledger)
    put("development",review,create)
    refs = ("methods", "locked", "decisions", "development", "inventory")
    frozen = {**hashes,**files(BASE/(name+".json") for name in refs)}
    put("frozen",frozen,create)
    print("Frozen",run.digest(BASE/"frozen.json"),flush=True)
    return ledger["histories"]


def evaluate(cache=None,create=False):
    if create:
        run.check(cache is not None and not (BASE/"evaluation.json").exists(), "Missing source or sealed")
    histories=prepare()
    if cache is not None:
        sources(cache)
        panel=operator_panel.build(cache,score=True)
        put("panel",panel,create)
        audit=check_operator_panel.verify(cache,panel)
        put("source_check",audit,create)
        print("Source checked",run.digest(BASE/"source_check.json"),flush=True)
    panel=read("panel")
    run.check(panel["meta"]==read("inventory"), "Inventory mismatch")
    plan, adaptation, groups = run.episodes.external(panel["rows"])
    info=transfer.support(groups)
    levels, components=transfer.loss_matrix(histories,adaptation,groups)
    summary=transfer.analyse(levels,info)
    put("losses",levels,create)
    put("components",components,create)
    checked=independent.verify_external(histories,adaptation,groups,levels)
    run.check(len(summary["contrasts"])==12,"Missing comparisons")
    signs = {action+"_"+sign:n for action,pair in checked["support"].items()
             for sign,n in pair.items()}
    run.check(signs==info["sign_groups"], "Sign support mismatch")
    statistics = check_operator_statistics.verify(levels,info,summary)
    draws = operator_permutations.analyse(histories,adaptation,groups,levels)
    put("summary", dict(summary,plan=plan,support=info,checks=checked,statistics=statistics,
                        reassignments=draws),create)
    run.check(methods()==read("methods")["files"], "Methods changed during evaluation")
    put("evaluation",files(BASE/(k+".json") for k in ("frozen",*OUTPUTS)),create)
    print("Joint",summary["criteria"],run.digest(BASE/"evaluation.json"))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    opt=parser.add_mutually_exclusive_group()
    opt.add_argument("--seal",type=Path)
    opt.add_argument("--freeze",action="store_true")
    opt.add_argument("--open",type=Path)
    opt.add_argument("--verify-source",type=Path)
    args=parser.parse_args()
    if args.seal:
        seal(args.seal)
    elif args.freeze:
        prepare(True)
    else:
        evaluate(args.open or args.verify_source,create=args.open is not None)
