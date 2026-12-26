"""Locked two-year evaluation. The default only replays from public scores."""
import argparse
from hashlib import sha256
from pathlib import Path

from scripts.evidence_lab import (
    run_lineage as run, lineage_rank as rank, lineage_supervision as sup,
    lineage_statistics as stats, lineage_trace as trace,
    check_lineage_effects, check_lineage_history, check_lineage_statistics, check_lineage_variants,
    lineage_corpus as corpus, lineage_corpus_check as source_audit,
    lineage_corpus_fetch as acquisition, lineage_corpus_publish as publication,
)

BASE, ROOT = run.BASE, run.ROOT
read, check, digest = run.read, run.check, run.digest
YEARS = ("2021","2020")


def record(name, value, create):
    run.verify(BASE/(name+".json"),value,create=create)
    return digest(BASE/(name+".json"))


def source_info():
    folder=BASE/"acquisition"
    publication.verify_public(docs=folder)
    manifest=read(folder/"public_manifest.json")
    required={"inventory.json","plan.json","requests.jsonl","selection.json","PROTOCOL.md"}
    check(required<=manifest["files"].keys(),"Incomplete acquisition manifest")
    for base,records in [(folder,manifest["files"]),(ROOT,manifest["sources"])]:
        for name,entry in records.items():
            f=base/name
            check(f.resolve().is_relative_to(base.resolve()) and not f.is_symlink(),"Indirect path")
            data=f.read_bytes().replace(b"\r\n",b"\n")
            check(entry["sha256"]==sha256(data).hexdigest() and entry["bytes"]==len(data),
                  "Changed acquisition input "+name)
    inventory=read(folder/"inventory.json")["years"]
    check(set(inventory)==set(YEARS),"Unexpected year")
    for y in YEARS:
        check(inventory[y]["sufficient"] and 60<=inventory[y]["topics"]<=100,
              "Insufficient independent groups in "+y)
    return inventory


def methods():
    modules=(rank,sup,stats,trace,check_lineage_effects,check_lineage_history,check_lineage_statistics,
             corpus,source_audit,acquisition,publication,check_lineage_variants)
    extra=[Path(m.__file__) for m in modules]+[Path(__file__),
           BASE/"acquisition/public_manifest.json",BASE/"slots.json",BASE/"ASSESSMENT.md"]
    extra.extend(Path(__file__).with_name(k+".py") for k in (
        "check_lineage","check_operator_bootstrap","operator_bootstrap","lineage_corpus_history",
        "operator_biblio_sources","operator_titles","trial_citations","attribution_corpus",
        "fetch_trial_titles","relish_corpus","memory_panel"))
    return dict(files={**run.description(),**{f.relative_to(ROOT).as_posix():digest(f) for f in extra}},
                groups=source_info(),draws=stats.DRAWS,seed=stats.SEED,tails=stats.TAIL,
                rank_unit=stats.RANK,supervisor_unit=stats.SUPERVISOR)


def quiet():
    check(not any((BASE/(k+".json")).exists() for k in
                  ("panel","source_check","summary","evaluation","2020_rank","2021_rank",
                   "2020_supervisor","2021_supervisor")),
          "New outcomes already available")


def seal():
    quiet()
    check(not (BASE/"frozen.json").exists(),"Already frozen")
    slots=read(BASE/"slots.json")
    check(slots["inputs"]==run.description(),"Development inputs changed")
    print("Methods",record("methods",methods(),True),flush=True)


def frozen(create=False):
    if create:
        quiet()
    record("methods",methods(),False)
    ledger=run.collect()
    slots=read(BASE/"slots.json")
    audit=check_lineage_history.verify(slots["plan"],slots["prior"],ledger,seed=slots["seed"])
    history=trace.summarize(ledger)
    history["verification"]=audit
    hashes=dict(methods=digest(BASE/"methods.json"),calls=digest(BASE/"locked.json"),
                development=record("development",history,create))
    print("Frozen",record("frozen",hashes,create),flush=True)
    return slots["prior"],ledger,history


def compare_matrices(columns,unit):
    summary=stats.summarize(columns,unit)
    verification=check_lineage_statistics.verify(columns,unit,summary)
    return dict(estimates=summary,bootstrap_check=verification)


def assess_year(prior,ledger,groups):
    print("Computing credit for",len(groups),"groups",flush=True)
    scores=rank.ranking(prior,groups,ledger)
    variants=check_lineage_variants.verify(prior,groups,ledger,scores)
    supervisor=sup.assess(scores,ledger)
    ranking=rank.contrasts(scores)
    costs=sup.contrasts(supervisor)
    audit=check_lineage_effects.verify(scores,supervisor,ledger,ranking,costs)
    contexts=sup.order_check(scores,ledger,supervisor)
    print("Matched decisions verified. Computing intervals",flush=True)
    results=compare_matrices(ranking,stats.RANK)
    decision=compare_matrices(costs,stats.SUPERVISOR)
    criteria={}
    for label,prefix in (("credit","credit_"),("memory","memory_"),("generator","generator_"),
                         ("references","vs_"),("proposals","proposal_")):
        part=[v["passes"] for k,v in results["estimates"].items() if k.startswith(prefix)]
        check(len(part)==(11 if label=="references" else 5),"Wrong family")
        criteria[label]=all(part)
    criteria["supervision"]=all(v["passes"] for v in decision["estimates"].values())
    criteria["support"]=supervisor["support"]["eligible"]
    return scores,supervisor,dict(ranking=results,supervision=decision,order=contexts,
                                   criteria=criteria,independent=audit,variants=variants)


def source(folder):
    folder=Path(folder).resolve(strict=True)
    publication.verify_public(folder,BASE/"acquisition")
    candidate=corpus.build(folder,score=True)
    audit=source_audit.verify(folder,panel=candidate)
    return candidate,run.earlier.serial(audit)


def evaluate(*, opening=None, verify_source=None):
    check(opening is None or verify_source is None,"Choose opening or verification")
    create=opening is not None
    prior,ledger,history=frozen()
    cache=opening if create else verify_source
    inventory=source_info()
    files={"freeze":digest(BASE/"frozen.json")}
    if cache is not None:
        panel,source_check=source(cache)
        files["panel"]=record("panel",panel,create)
        files["source_check"]=record("source_check",source_check,create)
    else:
        panel=read(BASE/"panel.json")
        files.update({k:digest(BASE/(k+".json")) for k in ("panel","source_check")})
    check(set(panel)==set(YEARS),"Two assessments required")
    annual={}
    for y in YEARS:
        check(panel[y]["meta"]==inventory[y],"Inventory changed")
        check(len(panel[y]["rows"])==inventory[y]["topics"],"Incomplete panel")
        groups=run.panels._index(panel[y]["rows"],6,9)
        values=[groups[k] for k in range(1,len(groups)+1)]
        scores,supervisor,annual[y]=assess_year(prior,ledger,values)
        for key,value in (("rank",scores),("supervisor",supervisor)):
            files[y+"_"+key]=record(y+"_"+key,value,create)
        print(y,annual[y]["criteria"],flush=True)
    outcome=dict(delivery=history["delivery_requirement"],exposure=history["exposure_requirement"],
                 **{y:all(v["criteria"].values()) for y,v in annual.items()})
    summary=dict(years=annual,requirements=outcome,joint=all(outcome.values()))
    files["summary"]=record("summary",summary,create)
    check(methods()==read(BASE/"methods.json"),"Methods changed during replay")
    print("Evaluation",record("evaluation",files,create),flush=True)
    return summary


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    stage=parser.add_mutually_exclusive_group()
    stage.add_argument("--seal",action="store_true")
    stage.add_argument("--freeze",action="store_true")
    stage.add_argument("--open",type=Path)
    stage.add_argument("--verify-source",type=Path)
    args=parser.parse_args()
    if args.seal:
        seal()
    elif args.freeze:
        frozen(create=True)
    else:
        evaluate(opening=args.open,verify_source=args.verify_source)
