"""Locked transfer of the same proposal stream to a second bibliographic endpoint."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path

from scripts.evidence_lab import (
    check_operator_biblio as independent,
    evaluate_feedback_operator as primary,
    evaluate_operator_forks as companion,
    operator_biblio_ranking as ranking,
    operator_biblio_sources as sources,
)

run, forks = primary.run, companion.forks
BASE = sources.BASE
OUTPUTS = ("panel", "source_check", "losses", "components", "summary", "fork_losses", "fork_summary")


def record(name, data, create):
    run.verify(BASE/(name+".json"), run.serial(data), create=create)


def read(name):
    return run.read(BASE/(name+".json"))


def inputs():
    files=[Path(p.__file__) for p in (sources,sources.check_operator_split,ranking,independent)]
    files.extend([Path(__file__),BASE/"PROTOCOL.md",BASE/"tables.py",forks.BASE/"methods.json"])
    for directory in ("labels","titles"):
        path=BASE/directory
        run.check((path/"public_manifest.json").is_file(),"Missing source manifest")
        files.extend(sorted(path.iterdir()))
    run.check(all(p.is_file() and not p.is_symlink() for p in files),"Unverified methods")
    return {**companion.methods(), **primary.files(files)}


def closed():
    forks.unexposed()
    run.check(not any((BASE/(n+".json")).exists() for n in ("frozen","evaluation",*OUTPUTS)),
              "Already exposed")


def seal(folder):
    closed()
    run.check(not any((BASE/(n+".json")).exists() for n in ("inventory","methods")),"Already sealed")
    methods=inputs()
    inventory,*_=sources.prepare(folder)
    run.check(methods==inputs(),"Input revision")
    record("inventory",inventory,True)
    record("methods",dict(files=methods,inventory=run.digest(BASE/"inventory.json"),
                          utc=datetime.now(timezone.utc).isoformat()),True)
    print("Transfer methods",run.digest(BASE/"methods.json"),"groups",inventory["groups"])


def check_record(create):
    if create:
        closed()
    methods=read("methods")
    run.check(inputs()==methods["files"] and run.digest(BASE/"inventory.json")==methods["inventory"],
              "Methods changed")
    companion.record("frozen",primary.files([forks.BASE/"methods.json",forks.BASE/"locked.json"]),False)
    files=[BASE/"methods.json",forks.BASE/"frozen.json",primary.BASE/"frozen.json"]
    record("frozen",primary.files(files),create)


def score(histories, proposals, rows):
    plan, adaptation, groups=run.episodes.external(rows)
    levels,parts=primary.transfer.loss_matrix(histories,adaptation,groups)
    info=primary.transfer.support(groups)
    summary=primary.transfer.analyse(levels,info)
    audit=primary.independent.verify_external(histories,adaptation,groups,levels)
    signs={action+"_"+sign:n for action,pair in audit["support"].items() for sign,n in pair.items()}
    run.check(signs==info["sign_groups"], "Sign disagreement")
    stats=primary.check_operator_statistics.verify(levels,info,summary)
    draws=primary.operator_permutations.analyse(histories,adaptation,groups,levels)
    report=dict(summary,plan=plan,support=info,checks=audit,statistics=stats,reassignments=draws)
    values,second=companion.scores.evaluate(proposals,adaptation,groups,summary["criteria"]["support"])
    other=companion.verify(proposals,adaptation,groups,values,second)
    return dict(losses=levels,components=parts,summary=report,
                fork_losses=values,fork_summary=dict(second,checks=other))


def evaluate(folder=None, create=False):
    check_record(False)
    if create:
        run.check(folder is not None and not (BASE/"evaluation.json").exists(), "Unavailable")
    histories=primary.prepare()
    proposals=forks.collect()
    if folder is not None:
        inventory,training,groups,titles,labels=sources.prepare(folder)
        record("inventory",inventory,False)
        rows=ranking.rank(training,groups,titles,labels)
        checked=independent.verify(training,groups,titles,labels,rows)
        record("panel",dict(meta=inventory,rows=rows),create)
        record("source_check",checked,create)
        print("Checked credits",run.digest(BASE/"source_check.json"),flush=True)
    panel=read("panel")
    run.check(panel["meta"]==read("inventory") and len(panel["rows"])==panel["meta"]["groups"]
              and len(panel["rows"])==len(panel["meta"]["group_sources"]), "Population changed")
    results=score(histories,proposals,panel["rows"])
    for name,value in results.items():
        record(name,value,create)
    check_record(False)
    record("evaluation",primary.files(BASE/(n+".json") for n in ("frozen",*OUTPUTS)),create)
    print("Transfer",results["summary"]["criteria"],results["fork_summary"]["criteria"],
          run.digest(BASE/"evaluation.json"))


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
        check_record(True)
    else:
        evaluate(args.open or args.verify_source,args.open is not None)
