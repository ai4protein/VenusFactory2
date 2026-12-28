"""Exploratory path accounting after opening both endpoints. No new selection."""
from collections import Counter
from itertools import product
import json
from pathlib import Path
import sys

from frame import need, pack, sha
from compare import Program, rows, batches, cases
from scoring import paths


def names(tree):
    if type(tree) is list:
        return set().union(*(names(child) for child in tree[1:]))
    return {tree} if type(tree) is str else set()


def formula(p):
    return sorted(names(p.to_data()["restore"]))


def scale(total,n):
    return round(1000*total/(43200*n),9)


def incidence(groups):
    labels = Counter()
    for _,targets in groups:
        for x,y,t,z in targets:
            labels["journals"] += 1
            labels["hits"] += z
            labels["three_hits"] += int(z==3)
            labels["zero_hits"] += int(z==0)
            labels["all_positive_prefix"] += int(x+y+t==9)
            labels["all_negative_prefix"] += int(x+y+t==0)
    return labels


def offer_and_gate(start,end,groups):
    # Fully rebuild support histories after each component swap.
    left,right = start.to_data(),end.to_data()
    versions = [Program(dict(offer=o["offer"],restore=g["restore"]))
                for o,g in product((left,right),repeat=2)]
    costs = Counter()
    changes = Counter()
    outcomes = Counter()
    shifts = Counter()
    for h,target in groups:
        all_cases = [cases(p,h,target,"own") for p in versions]
        for (x,y,t,z),decisions in zip(target,zip(*all_cases,strict=True),strict=True):
            old,_,_,new = decisions
            for j,decision in enumerate(decisions):
                costs[j] += decision["loss"]
            k = x+y+t
            tag = "all" if k==9 else "none" if k==0 else "mixed"
            delta = old["loss"]-new["loss"]
            shifts[tag] += delta
            outcomes[tag] += 1
            changes["offer"] += int(old["q"]!=new["q"])
            changes["forecast"] += int(old["prediction"]!=new["prediction"])
            changes["return_action"] += int(old["restore"]!=new["restore"])
            changes["improved"] += int(delta>0)
            changes["worsened"] += int(delta<0)
    a,b,c,d = (costs[j] for j in range(4))
    need(a-d==sum(shifts.values()))
    return dict(costs=[a,b,c,d],changes=changes,frequency=outcomes,by_prefix=shifts)


def partition(pairs,groups):
    records = [offer_and_gate(a,b,groups) for a,b in pairs]
    a,b,c,d = [sum(v) for v in zip(*(r["costs"] for r in records),strict=True)]
    n = len(records)*len(groups)*6
    # Report the two orders and the mean attribution of each expression.
    return dict(losses=[scale(q,n) for q in (a,b,c,d)],overall=scale(a-d,n),
                offer=scale(a-c+b-d,2*n),gate=scale(a-b+c-d,2*n),
                by_prefix={k:scale(sum(r["by_prefix"][k] for r in records),n)
                           for k in ("none","mixed","all")},
                writers=records)


def paired_evidence(progs,groups,mode):
    # Keep all writers for the locked analysis. Here quantify the direct
    # sensitivity to dropping the entire lineage with an invalid control offer.
    def values(i,arm):
        ret = []
        for h,t in groups:
            ret.append(sum(x["loss"] for x in cases(progs[arm,i,4],h,t,mode)))
        return ret

    result = {}
    for arm in ("permuted","unaided"):
        changes = []
        for i in range(3):
            changes.append([a-b for a,b in zip(values(i,arm),values(i,"paired"),strict=True)])
        n = len(groups)*6
        result[arm] = dict(by_writer=[scale(sum(v),n) for v in changes],
                           omit=[scale(sum(sum(v) for j,v in enumerate(changes) if i!=j),2*n)
                                 for i in range(3)])
    return result


def changes(programs,held,answers):
    progs = paths(programs)
    variables = {a:[[formula(progs[a,i,g]) for i in range(3)] for g in range(5)]
                 for a in ("paired","permuted","unaided")}
    reports = {}
    for task,raw in held.items():
        groups = [batches(rows(item,12))[0] for item in raw]
        report = dict(incidence=incidence(groups),
                      sensitivity={m:paired_evidence(progs,groups,m) for m in ("recent","own")})
        controls = answers[task]["results"]["own"]["profiles"]["paired"]
        for label,j,k in (("final",0,4),("third",2,3)):
            detail = partition([(progs["paired",i,j],progs["paired",i,k]) for i in range(3)],groups)
            need(detail["losses"][0]==controls[j]["warm"] and detail["losses"][3]==controls[k]["warm"])
            report[label] = detail
        reports[task] = report
    return dict(restore_variables=variables,endpoints=reports)


def diagnostic(root):
    from approval_probe import probe
    from replay import authenticate
    from writer import sealed
    original = json.loads((root/"results.json").read_bytes())
    signature = json.loads((root/"replay.lock").read_bytes())["signature"]
    need(original["signature"]==signature)
    programs,_,dev,seal,_ = authenticate(root,signature)
    held = json.loads(sealed(root/"held.json",seal["held"]))
    report = changes(programs,held,original["answers"])
    report["development"] = probe(dev,programs)
    return pack(report)


if __name__=="__main__":
    root = Path(__file__).resolve().parent
    output = diagnostic(root)
    path = root/"diagnosis.json"
    if sys.argv[1:]==["--save"]:
        with path.open("xb") as f:
            f.write(output)
    else:
        need(len(sys.argv)==1 and path.read_bytes()==output)
    print(sha(output))
