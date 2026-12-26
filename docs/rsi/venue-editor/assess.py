"""Audit a locked campaign before any held-out projection or public replay."""
from __future__ import annotations
import argparse
import json

from enroll import source, HERE, PRIVATE, require, records
import check_ledger
import check_votes
import run_editor as run
import trajectories as t
import supervision
from uncertainty import summarize
from partition import TEST

DRAWS = 60000
LEVEL = 1-.05/(2*len(TEST))


def transport_checks(ledger):
    counts = {}
    for arm in ("real","fixed","rotated","masked","same","hidden","repeat"):
        group = [ledger["history"][f"{p}-{arm}"] for p in t.PATHS]
        counts[arm] = [sum(row[i]["child"] is not None for row in group) for i in range(5)]
    return dict(valid=counts, enough=all(min(v)>=10 for v in counts.values()))


def intervention_checks(ledger,texts):
    true = [ledger["history"][f"{p}-real"] for p in t.PATHS]
    report = {}
    for arm in ("masked","rotated","fixed","same","hidden","repeat"):
        alt = [ledger["history"][f"{p}-{arm}"] for p in t.PATHS]
        def distinct(i,field):
            return sum(x[i][field]!=y[i][field] for x,y in zip(true,alt))
        affected = sum(any(x[j]["installed"]!=y[j]["installed"]
                           and x[j+1]["child"] is not None and y[j+1]["child"] is not None
                           and x[j+1]["child"]!=y[j+1]["child"] for j in range(4))
                       for x,y in zip(true,alt))
        prompts = [sum(texts[x[i]["slot"]]!=texts[y[i]["slot"]] for x,y in zip(true,alt))
                   for i in range(5)]
        report[arm] = dict(different_prompts=prompts,
                           differences={k:[distinct(i,k) for i in range(5)]
                                        for k in ("slot","child","action","installed")},
                           parent_then_child=affected if arm in t.LINEAGES else None)
    return report


def audit():
    ledger = run.run()
    account = check_ledger.audit(HERE)
    plan = run.read(HERE/"registration.json")
    texts = {k:run.read(HERE/"calls"/(k+".json"))["prompt"] for k in ledger["usage"]}
    checked = check_votes.verify(run.read(HERE/"development.json"),plan,
                                 (HERE/"instruction.txt").read_text(encoding="utf8"),ledger,texts)
    require(account["verified"] and checked["verified"],"Independent replay failed")
    return dict(accounting=account,votes=checked, historical=supervision.historical(ledger),
                feasibility=transport_checks(ledger), exposure=intervention_checks(ledger,texts),
                unique_prompts=[len({texts[k] for k in wave}) for wave in ledger["order"]]),ledger,plan


def approved():
    result,ledger,plan = audit()
    require(run.read(HERE/"campaign.json")==json.loads(source.encoded(result)),"Changed campaign")
    require(result["feasibility"]["enough"] and
            not result["accounting"]["physical"]["all"]["reported_model_mismatch"],
            "Inadequate delivery. Keep assessments closed.")
    return ledger,plan


def project():
    """Private transformation only. Read both assessments under the same lock."""
    import fit_venues as fit
    import check_panel
    import partition
    approved()
    partition.frozen()
    folds,signature = partition.load_folds()
    require(signature==run.read(HERE/"roster.json") and
            run.read(HERE/"routing.json")==source.read(PRIVATE/"routing.json"),"Unmatched outcomes")
    raw = (PRIVATE/"parents.json").read_bytes()
    require(records.digest(raw)==run.read(HERE/"verification.json")["models"],"Parent changed")
    models = json.loads(raw)
    binding = dict(campaign=run.digest(HERE/"campaign.json"),panels={})
    for fold in TEST:
        rows = folds[fold]
        y = fit.labels(fold,rows,assessment=True)
        for column in (0,1):
            name = f"{fold}-{column}.json"
            panel = fit.build(rows,y,models,column)
            counts = check_panel.verify(rows,y,models,column,panel)
            encoded = source.encoded(panel)
            source.save(PRIVATE/name,encoded)
            binding["panels"][name] = dict(sha256=records.digest(encoded),check=counts)
    source.save(PRIVATE/"assessment.json",source.encoded(binding))
    print("Verified and bound",len(binding["panels"]),"numerical panels")


def panel_from(base, manifest, fold, column):
    name = f"{fold}-{column}.json"
    check = manifest["panels"][name]
    require(run.digest(base/name)==check["sha256"] and check["check"]["verified"],"Panel changed")
    panel = run.read(base/name)
    counts = run.read(HERE/"roster.json")[fold]
    require(len(panel["blocks"])==counts["journals"] and sum(panel["blocks"])==counts["blocks"]
            and counts["n"]==check["check"]["articles"], "Unexpected assessment dimensions")
    return panel


def summaries(primary,secondary,ledger,seed,development,reference,fold,draws=DRAWS):
    target = "adjusted"
    n = primary["blocks"]
    require(n==secondary["blocks"],"Alternative definition differs in size")
    _,curves = t.learning_curve(development,seed,target,t.source_rows(primary,target),n,reference[target])
    estimates,report = t.evaluate(primary,ledger,target,reference[target],curves)
    _,lexical = t.evaluate(primary,ledger,"title",reference["title"])
    _,descriptor = t.evaluate(secondary,ledger,target,reference[target])
    offers,missing = supervision.bank(primary,ledger)
    outer,judges = supervision.evaluate(offers,missing,ledger)
    width = len(development["blocks"])//30
    _,full = supervision.evaluate(offers,missing,ledger,width)
    def intervals(tag,values):
        number = int(t.e.rank("uncertainty",seed,fold,tag)[:16],16)
        return summarize(values,number,draws=draws,level=LEVEL)
    return dict(primary=report,title=lexical,descriptor=descriptor,
                inference=intervals("blocks",estimates),outer=judges,
                outer_inference=intervals("groups",outer),outer_full_width=full)


def evaluate(base):
    ledger,plan = approved()
    manifest = run.read(base/"assessment.json")
    require(manifest["campaign"]==run.digest(HERE/"campaign.json"),"Wrong campaign")
    development = run.read(HERE/"development.json")
    reference = {k:v["models"] for k,v in run.read(HERE/"support.json")["by_parent"].items()}
    for fold in TEST:
        first,last = [panel_from(base,manifest,fold,i) for i in (0,1)]
        output = summaries(first,last,ledger,plan["seed"],development,reference,fold)
        name = f"results-{fold}.json"
        blob = source.encoded(output)
        if base==PRIVATE:
            source.save(base/name,blob)
        else:
            compare(run.read(base/name),json.loads(blob))
        print(fold,"replayed",len(output["inference"]["contrasts"]),
              "inner and",len(output["outer_inference"]["contrasts"]),"outer contrasts")


def compare(a,b):
    """Allow only tiny binary64 variations across scientific library builds."""
    if type(a) is dict and type(b) is dict and a.keys()==b.keys():
        for k in a:
            compare(a[k],b[k])
    elif type(a) is list and type(b) is list and len(a)==len(b):
        for u,v in zip(a,b):
            compare(u,v)
    elif type(a) is float and type(b) is float:
        require(abs(a-b)<1e-9, "Numerical result changed")
    else:
        require(type(a) is type(b) and a==b,"Replay result changed")


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--audit",action="store_true")
    modes.add_argument("--project",action="store_true")
    modes.add_argument("--score",action="store_true")
    args = parser.parse_args()
    if args.audit:
        outcome,_,_ = audit()
        source.save(PRIVATE/"campaign.json",source.encoded(outcome))
        print(json.dumps(outcome["feasibility"]))
    elif args.project:
        project()
    else:
        evaluate(PRIVATE if args.score else HERE)
