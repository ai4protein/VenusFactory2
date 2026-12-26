"""Test transferred supervisors on a common bank of upgrades to each path's own G1."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from math import fsum, hypot, isfinite, sqrt
from pathlib import Path
from statistics import stdev

from scripts.evidence_lab import (
    check_operator_supervision as check_gate,
    evaluate_operator_biblio as extension,
    operator_supervision as gate,
)


primary, companion = extension.primary, extension.companion
run, forks = primary.run, companion.forks
BASE = run.BASE/"supervision"
BASIC = ("g1","g3","empty","empirical","prior20","all","none","shuffled")
SINGLE = ("reject","accept","rollback")
CONTRASTS = (*BASIC,*SINGLE,"gain_g1","gain_g3")
PATHS = tuple(map(str,range(1,13)))
ARMS = ("aligned",*BASIC[2:],*SINGLE)
CORPORA = ("topics","evidence")
check = run.check


def record(name, value, create):
    run.verify(BASE/(name+".json"),run.serial(value),create=create)


def pair(rows):
    """Two conditional uncertainty components. Rows are parents and columns are triples."""
    n=len(rows[0])
    check(n>=50 and len(rows)==12 and all(len(r)==n and all(map(isfinite,r)) for r in rows),
          "Missing or nonfinite observations")
    parents=[fsum(r)/n for r in rows]
    triples=[fsum(c)/12 for c in zip(*rows,strict=True)]
    mu=fsum(parents)/12
    p,q=stdev(parents)/sqrt(12),stdev(triples)/sqrt(n)
    half=4*hypot(p,q)
    def span(a):
        total=fsum(a)
        omit=[(total-v)/(len(a)-1) for v in a]
        return [min(omit),max(omit)]
    return dict(pp=mu,parent_se=p,triple_se=q,adjusted=[mu-half,mu+half],
                by_parent=parents,by_triple=triples,omit_parent=span(parents),omit_triple=span(triples))


def report(levels,counts,audit,delivery):
    n=audit["triples"]
    check(n>=50 and set(levels)==set(counts)==set(ARMS) and
          audit["verified_choices"]==len(ARMS)*12*6*n*9 and
          audit["verified_losses"]==len(ARMS)*12*6*n, "Incomplete replay")
    means={}
    for key,values in levels.items():
        check(set(values)==set(PATHS) and all(len(v)==6 for v in values.values())
              and len(counts[key])==6,"Invalid trajectory")
        means[key]=[]
        for g in range(6):
            rows=[values[p][g] for p in PATHS]
            check(all(len(r)==n and all(isfinite(x) and 0<=x<=100 for x in r) for r in rows),
                  "Invalid regret")
            mu=fsum(x for r in rows for x in r)/(12*n)
            state=counts[key][g]
            check(state["offers"]==108*n and abs(state["mean_regret_pp"]-mu)<1e-10 and
                  abs(state["regret_bp"]/(200*108*n)-mu)<1e-10, "Incorrect realized cost")
            check(sum(t["offers"] for t in state["actual"].values())==108*n and
                  sum(t["offers"] for t in state["original"].values())==108*n,"Action support")
            means[key].append(mu)

    estimates={k:[] for k in CONTRASTS}
    for p in PATHS:
        matrix={k:[] for k in CONTRASTS}
        for i in range(n):
            row={a:[r[i] for r in values[p]] for a,values in levels.items()}
            for g in range(6):
                delta=row["shuffled"][g]-row["aligned"][g]
                summed=fsum(row[k][g]-row["aligned"][g] for k in SINGLE)
                check(abs(summed-delta)<1e-10,"Single-arm effects do not add up")
            for name in matrix:
                matrix[name].append(primary.transfer.difference(row,name))
        for k,v in matrix.items():
            estimates[k].append(v)
    contrasts={k:pair(v) for k,v in estimates.items()}
    alignment=[s-a for s,a in zip(means["shuffled"],means["aligned"],strict=True)]
    signs={f"{k}_{d}" for k in SINGLE for d in ("positive","negative")}
    conditions=dict(support=set(audit["support"])==signs and min(audit["support"].values())>=20,
                    delivery=set(delivery)==set(forks.ARMS) and min(delivery.values())>=48,
                    practical=all(contrasts[k]["adjusted"][0]>.01 for k in BASIC),
                    channels=all(contrasts[k]["adjusted"][0]>0 for k in SINGLE),
                    increasing=all(contrasts[k]["adjusted"][0]>0 for k in ("gain_g1","gain_g3")),
                    monotone=all(means["aligned"][g]<=means["aligned"][g-1] and
                                 alignment[g]>=alignment[g-1] for g in range(2,6)))
    conditions["sustained_transfer"]=all(conditions.values())
    return dict(means=means,alignment=alignment,contrasts=contrasts,delivery=delivery,checks=audit,
                criteria=conditions)


def methods():
    files=[Path(p.__file__) for p in (gate,check_gate)]
    files.extend([Path(__file__), BASE/"PROTOCOL.md",BASE/"tables.py",extension.BASE/"methods.json"])
    return {**extension.inputs(), **primary.files(files)}


def seal():
    extension.closed()
    check(not (BASE/"methods.json").exists(),"Already sealed")
    record("methods",dict(files=methods(),utc=datetime.now(timezone.utc).isoformat()),True)


def frozen(create):
    if create:
        forks.unexposed()
        check(not (BASE/"frozen.json").exists(),"Already frozen")
    extension.check_record(False)
    check(methods()==run.read(BASE/"methods.json")["files"], "Changed code")
    record("frozen",primary.files([BASE/"methods.json",extension.BASE/"frozen.json"]),create)


def parents():
    refs=[primary.BASE/(n+".json") for n in ("frozen",*primary.OUTPUTS)]
    check(primary.files(refs)==primary.read("evaluation"),"Changed topic evaluation")
    refs=[extension.BASE/(n+".json") for n in ("frozen",*extension.OUTPUTS)]
    check(primary.files(refs)==extension.read("evaluation"),"Changed second evaluation")
    refs=[forks.BASE/p for p in ("frozen.json","losses.json","summary.json")]
    companion.record("evaluation",primary.files([*refs,primary.BASE/"evaluation.json"]),False)
    return [path/"evaluation.json" for path in (primary.BASE,forks.BASE,extension.BASE)]


def evaluate(create=False):
    frozen(False)
    check(not create or not (BASE/"evaluation.json").exists(),"Evaluation already closed")
    files=[*parents(), BASE/"frozen.json"]
    stream=primary.prepare()
    proposals=forks.collect()
    delivery={k:sum(not r["error"] for r in proposals["results"].values() if r["arm"]==k)
              for k in forks.ARMS}
    results={}
    for corpus,path in zip(CORPORA,(forks.BASE/"losses.json",extension.BASE/"fork_losses.json"),strict=True):
        offers=run.read(path)
        levels,counts,choices=gate.run(stream,offers)
        audit=check_gate.verify(stream,offers,levels,choices)
        results[corpus]=report(levels,counts,audit,delivery)
        for key,payload in (("losses",levels),("actions",counts),("choices",choices)):
            name=corpus+"_"+key
            record(name,payload,create)
            files.append(BASE/(name+".json"))
        print(corpus,results[corpus]["criteria"],flush=True)
    record("summary",results,create)
    frozen(False)
    record("evaluation",primary.files([*files, BASE/"summary.json"]),create)
    print("Supervisors",run.digest(BASE/"evaluation.json"))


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
