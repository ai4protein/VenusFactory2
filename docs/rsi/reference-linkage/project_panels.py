"""Project the assigned contexts only. Evaluation requires verified policy traces."""
import json
import os
from pathlib import Path
import sys

import catalogue as c
import corpus
import local_covariates
import panel_check
import panels
import place_reviews as plan
from catalogue import HERE, PRIVATE, need, new, pack, read, sha

SPLIT="922c467993afb0724daf5afcb92b6900d051f9cfd06ef91e9790ca830d11db69"
CORPUS="3caee66a5807d6374bbae25f3a67353a700301a75cd7809df7121647b4df13e6"
LOCK=HERE/"projection.lock"
ROUTES=HERE/"routes_verified.lock"
FILES=("PROJECTION.md","panels.py","panel_check.py","test_panels.py","project_panels.py",
       "test_projection.py","coding.py","local_covariates.py","catalogue.py",
       "draws.lock","placement.lock","placement.json","corpus.json","corpus.lock",
       "exclusions.json","identity_scan.json","ANALYSIS.md","PLACEMENT.md","METHOD_ORDER.md")


def questions(stage):
    need(stage in plan.STAGES)
    return HERE/("questions_"+stage+".json")


def record(stage):
    need(stage in plan.STAGES)
    return HERE/(stage+".lock")


def method():
    need(sha(read(corpus.REPORT))==CORPUS)
    draws=json.loads(read(plan.DRAW_LOCK))
    need(draws["plan"]==SPLIT and draws["placement"]==sha(read(plan.REPORT)))
    need(set(draws["seeds"])==set(plan.STAGES) and len(set(draws["seeds"].values()))==2)
    need(json.loads(read(plan.REPORT))["summary"]["ready"] is True)
    return dict(placement=SPLIT,corpus=CORPUS,files=c.hashes(FILES),
                seeds=draws["seeds"],width=panels.WIDTH,randomization=panels.CONTEXT)


def slots(schedule,stage):
    def each(role):
        result=[]
        for row in schedule.values():
            for item in row["histories"]:
                need(set(item)=={"audit","delay"})
                if role=="support":
                    result.extend(k for parts in item.values() for k,n in parts)
            if role=="endpoint":
                result.extend(k for k,n in row["held"])
        need(len(set(result))==len(result))
        return set(result)
    need(stage in plan.STAGES and set(schedule)==set(plan.p.GROUPS))
    groups={key:each(key) for key in plan.STAGES}
    need(groups["support"].isdisjoint(groups["endpoint"]))
    return groups[stage]


def guard(stage,selected):
    """Constrain the two separate projection processes. This is a check for accidental reads."""
    need(stage in plan.STAGES)
    allowed={corpus.paths(k)[1] for k in selected}
    allowed.update({plan.ROSTER,plan.earlier.ROSTER,corpus.scan.ROSTER,corpus.edition.LIST,
                    corpus.edition.pilot.ROSTER,plan.seed_file(stage)})
    allowed.update(corpus.paths(k)[0] for k in range(445))
    previous=HERE.parent/"adaptive-audit"
    root=PRIVATE.parent
    tree=HERE.parents[2]

    def rule(event,args):
        corpus.frame.offline(event,args)
        if event!="open" or not isinstance(args[0],(bytes,str,os.PathLike)):
            return
        name=Path(os.path.abspath(os.fsdecode(args[0])))
        if name.is_relative_to(root) and not name.is_relative_to(tree) and name not in allowed:
            raise PermissionError("other local material")
        if name.is_relative_to(previous) and name.name not in corpus.scan.SCRIPTS:
            raise PermissionError("other study")
        if name.is_relative_to(HERE) and name in {questions("support" if stage=="endpoint" else "endpoint")}:
            raise PermissionError("other questions")
        if name.is_relative_to(HERE) and name.name.startswith("route_"):
            raise PermissionError("no decisions in feature pipeline")
    return rule


def probe(hook,stage):
    other="support" if stage=="endpoint" else "endpoint"
    for f in (plan.seed_file(other),questions(other),corpus.WORDS/"canary",HERE/"route_01.json",
              HERE.parent/"adaptive-audit"/"drafts.json"):
        try:
            hook("open",(str(f),"r",0))
        except PermissionError:
            continue
        raise ValueError("missing boundary")


def verify_receipt(obj,pin,support,decisions):
    need(set(obj)=={"plan","projection","support","routes","checks","decision_ledger"})
    need(obj["projection"]==pin and obj["support"]==support and obj["decision_ledger"]==decisions)
    need(obj["checks"]==["scalar","all_fields","all_offsets"])
    need(len(obj["routes"])==24)
    need(all(isinstance(x,str) and len(x)==64 and all(k in "0123456789abcdef" for k in x)
             for x in (obj["plan"],*obj["routes"].values())))
    need(set(obj["routes"])=={f"route_{g}_{i:02d}.json" for g in plan.p.GROUPS for i in range(12)})


def barrier(stage,pin,proof):
    if stage=="support":
        need(proof is None)
        return
    need(stage=="endpoint" and proof is not None)
    raw=read(ROUTES)
    need(sha(raw)==proof)
    obj=json.loads(raw)
    verify_receipt(obj,pin,sha(read(record("support"))),sha(read(HERE/"routes.lock")))
    ledger=json.loads(read(HERE/"routes.lock"))
    need(ledger["routes"]==obj["routes"] and ledger["plan"]==obj["plan"])
    need(obj["plan"]==sha(read(HERE/"policy.lock")))
    need(all(sha(read(HERE/k))==digest for k,digest in obj["routes"].items()))


def transform(data,selection,score):
    result={}
    for g,blocks in selection.items():
        rows=[]
        for block in blocks:
            row={}
            for role,choices in block.items():
                items=[]
                for j,i,options,label in choices:
                    need(options[label]==data[j]["item"]["links"][i][1])
                    x=score(corpus.sequences(data[j]),options,i)
                    items.append([label,list(map(list,x))])
                row[role]=items
            rows.append(row)
        result[g]=rows
    return result


def audit_sizes(doc,stage,summary):
    total=panels.check(doc,stage)
    support=stage=="support"
    for g,rows in doc.items():
        s=summary["strata"][g]
        need(len(rows)==s["histories" if support else "evaluation"])
        for label in (("audit","delay") if support else ("held",)):
            need(sum(len(row[label]) for row in rows)==s[label+"_contexts"])
    return total


def project(stage,pin,proof,build):
    sys.addaudithook(corpus.frame.offline)
    need(stage in plan.STAGES and sha(read(LOCK))==pin and read(LOCK)==pack(method()))
    barrier(stage,pin,proof)
    schedule=plan.open_schedule(SPLIT)
    chosen=slots(schedule,stage)
    rule=guard(stage,chosen)
    sys.addaudithook(rule)
    probe(rule,stage)
    if build:
        need(not questions(stage).exists() and not record(stage).exists())
    digest=json.loads(read(plan.DRAW_LOCK))["seeds"][stage]
    random=plan.seed(stage,digest)
    pool=plan.earlier.checked(plan.EARLIER)
    need(pack(schedule)==pack(plan.p.allocate(pool)[0]))
    _,data=corpus.recover(plan.earlier.CORPUS,full=False)
    need(sha(pack(data))==json.loads(read(corpus.REPORT))["projection"])
    source={r["slot"]:(r,data[r["slot"]]["item"]["links"]) for r in pool if r["slot"] in chosen}
    need(set(source)==chosen)
    make=panels.select if build else panel_check.replay
    score=local_covariates.score if build else panel_check.independent
    selection=make(schedule,stage,random,source)
    obj=transform(data,selection,score)
    total=audit_sizes(obj,stage,json.loads(read(plan.REPORT))["summary"])
    receipt=dict(plan=pin,stage=stage,decisions=proof,seed=digest,reviews=len(chosen),questions=total,
                 panels=sha(pack(selection)),payload=sha(pack(obj)))
    if build:
        new(questions(stage),obj)
        new(record(stage),receipt)
    need(read(questions(stage))==pack(obj) and read(record(stage))==pack(receipt))
    print(stage,"reviews",len(chosen),"questions",total,"receipt",sha(read(record(stage))))


def main(args):
    if args==["--plan"]:
        plan.earlier.protection()
        need(not any(f.exists() for k in plan.STAGES for f in (record(k),questions(k))))
        new(LOCK,method())
        print("projection",sha(read(LOCK)))
    else:
        need(len(args) in (3,4) and args[0] in ("--make","--verify"))
        project(args[1],args[2],args[3] if len(args)==4 else None,args[0]=="--make")


if __name__=="__main__":
    main(sys.argv[1:])
