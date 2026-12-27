"""Verified local reduction of numerical outputs for independent replay.

A public replay can check the decisions conditional on the recorded hits.
It cannot check the assignments, the index snapshot or the actual answers.
"""
from pathlib import Path
import sys
from collections import Counter

import numeric_replay as numeric
import writing as w
import decisions
import scientist_replay
import assessment
import diagnostic_trace as trace
from release import data, BLIND, PANELS
from tally import ROOT, need, digest, wire, protect


RELEASE_INDEX = "e7162b376186eafb312022d6280403df77fa8b9b177a276ef04b5a46e4a232c4"


def coverage(records):
    plans = data(ROOT/"blind.json",BLIND)["panels"]
    def check(rows,name):
        expected = plans[name]
        rec = decisions.baselines(rows)
        need(rec["slots"]==expected["slots"] and rec["coverage"]==expected["available"] and
             [v["ties"] for v in list(rec["ranking"].values())[:12]]==expected["cutoff_ties"],
             "unblinded and blind budgets disagree")
    check(records[0]["fitted"]["fit"],"fit")
    for g,record in enumerate(records):
        check(record["blocks"],PANELS[g])


def usage_summary(items):
    count = lambda seq:dict(Counter(seq))
    rows = [v for group in items for v in group["calls"]["slots"].values()]
    def subset(selected):
        return dict(n=len(selected),successful=sum(r["error"] is None for r in selected),
                    totals=w.usage(selected),time=sum(r["seconds"] for r in selected),
                    failures=count(r["error"] for r in selected if r["error"]),
                    reconnects=sum(r["reconnections"] for r in selected),
                    fallback=sum(r["https_retry"] for r in selected),
                    unknown_model=sum(r["actual_model"] is None for r in selected),
                    unknown_effort=sum(r["observed_effort"] is None for r in selected))
    groups = {"shared":subset(list(items[0]["calls"]["slots"].values()))}
    formulas,inputs = [],[]
    for arm in w.ARMS:
        branch = [s for item in items[1:] for k,s in item["calls"]["slots"].items()
                  if k.split("-")[1]==arm]
        groups[arm] = subset(branch)
    for name,dest in (("formula_digest",formulas),("prompt_sha256",inputs)):
        for item in items:
            selected = [r[name] for r in item["calls"]["slots"].values() if r.get(name)]
            dest.append(dict(available=len(selected),distinct=len(set(selected))))
    return dict(total=subset(rows),groups=groups,formulas=formulas,prompts=inputs)


def overview(items):
    stats = numeric.replay(items)
    records = [pair["evaluation"] for pair in items]
    coverage(records)
    return dict(development=stats,resources=usage_summary(items),assigned_hits=scientist_replay.verify(records))


def comparison(items,diagnostic,rankings):
    history = [pair["evaluation"]["decisions"] for pair in items]
    need(len(items)==5 and set(rankings)==set(diagnostic["conditions"])==
         {"original","popularity","prior_removed"},"diagnostic scope")
    chain = digest(wire([w.PLAN,w.TEXT,BLIND]))
    for item in items:
        chain = digest(wire(dict(previous=chain,calls=digest(wire(item["calls"])),
                                 evaluation=digest(wire(item["evaluation"])))))
    gate = digest(wire(dict(protocol=w.PLAN,chain=chain,blind=BLIND)))
    need(chain==diagnostic["chain"] and gate==diagnostic["gate"] and
         diagnostic["exposure"]==assessment.PREVIOUS,"frozen diagnostic identity")
    expected = data(ROOT/"blind.json",BLIND)["panels"]["diagnostic"]
    layout = [row["questions"] for row in diagnostic["conditions"]["original"]["blocks"]]
    need(layout and sum(layout)*5==expected["slots"],"diagnostic layout")
    for key,report in diagnostic["conditions"].items():
        need([row["questions"] for row in report["blocks"]]==layout,"paired diagnostic layout")
        if key in ("original","popularity"):
            scores = decisions.baselines(report["blocks"])
            need(scores["slots"]==expected["slots"] and scores["coverage"]==expected["available"]
                 and [s["ties"] for s in list(scores["ranking"].values())[:12]]==expected["cutoff_ties"],
                 "diagnostic bank mismatch")
        ref = items[0]["evaluation"]["fitted"]["reference"]
        if key=="prior_removed":
            alternative = report["alternative"]
            need(alternative["previous_reference"]==ref,"prior reference drift")
            ref = max(range(15),key=lambda i:sum(b["raw"][i] for b in alternative["fit"]))
        need(report["reference"]==ref,"diagnostic reference")
        table = rankings[key]
        need(report["trace"]==digest(wire(table)),"anonymous measurements")
        trace.compare(report,table,history)


def inspect(folder):
    names = {f"generation_{g}.json" for g in range(1,6)}
    names.update(("development.json","diagnostic.json","trace_original.json",
                  "trace_popularity.json","trace_prior_removed.json"))
    need(folder.is_dir() and not folder.is_symlink() and
         {f.name for f in folder.iterdir()}==names|{"evidence.json"},"public contents")
    index = data(folder/"evidence.json",None)
    need(set(index)=={"plan","prompt","source","files"} and set(index["files"])==names
         and all(numeric.sha(x) for x in index["files"].values()),"index fields")
    need(index["plan"]==w.PLAN and index["prompt"]==w.TEXT and index["source"]==BLIND,
         "protocol change")
    need(digest(wire(index))==RELEASE_INDEX,"release index")
    files = index["files"]

    def get(name):
        return data(folder/name,files[name])
    items = [get(f"generation_{g}.json") for g in range(1,6)]
    replay = overview(items)
    need(wire(replay)==wire(get("development.json")),"development summary")
    diagnostic = get("diagnostic.json")
    diagnostics_safe(diagnostic)
    rankings = {k:get("trace_"+k+".json") for k in ("original","popularity","prior_removed")}
    comparison(items,diagnostic,rankings)
    return replay,diagnostic


def diagnostics_safe(out):
    need(set(out)=={"chain","exposure","gate","overlap","conditions"} and
         all(numeric.sha(out[k]) for k in ("chain","exposure","gate")),"diagnostic identity")
    need(set(out["overlap"])==set(PANELS)|{"fit","diagnostic","all","second_half"},"overlap keys")
    for r in out["overlap"].values():
        need(set(r)=={"items","links","repeated","maximum","concentration","prior"},"concentration")
        for k in ("items","links"):
            need(type(r[k]) is int and 0<=r[k]<10**7,"concentration size")
        for k in ("repeated","maximum","concentration","prior"):
            need(r[k] is None or type(r[k]) in (int,float) and 0<=r[k]<=1,"proportion")
    for key,report in out["conditions"].items():
        need(report.get("blocks"),"complete replay needs a diagnostic panel")
        need(set(report)=={"reference","blocks","alternative","submitted","installed",
                           "trace","counterfactuals"},"diagnostic fields")
        need(type(report["reference"]) is int and 0<=report["reference"]<15,"reference")
        for info in report["blocks"]:
            copy = dict(info)
            if key=="popularity":
                n = copy.pop("excluded_credit")
                need(type(n) is int and 0<=n<=copy["questions"],"item credit")
            numeric.metrics(copy)
        if key=="prior_removed":
            ref = report["alternative"]
            need(set(ref)=={"fit","slopes","previous_reference","previous_hits"} and
                 type(ref["previous_reference"]) is int and 0<=ref["previous_reference"]<15 and
                 type(ref["previous_hits"]) is int and 0<=ref["previous_hits"]<=
                 sum(min(r["reachable"],r["available"]) for r in report["blocks"]),"other reference")
            for row in ref["fit"]:
                numeric.metrics(row)
            need(len(ref["slopes"])==3,"fits")
            for row in ref["slopes"]:
                numeric.l.vector(row,12,-10**9,10**9)
        else:
            need(report["alternative"] is None,"unexpected alternative")


def reduce_locally(vault):
    """Make a private export for review. Does not write to a checkout."""
    import trajectory
    trajectory.permissions(vault,5,diagnostic=True)
    items,_ = numeric.verified(vault,5)
    summary = overview(items)
    diagnostic = data(vault/"diagnostic-report.json",None)
    diagnostics_safe(diagnostic)
    rankings = {k:data(vault/("rank-trace-"+k+".json"),diagnostic["conditions"][k]["trace"])
                for k in ("original","popularity","prior_removed")}
    comparison(items,diagnostic,rankings)
    files = {f"generation_{g}.json":item for g,item in enumerate(items,1)}
    files.update({"trace_"+k+".json":v for k,v in rankings.items()})
    files.update({"development.json":summary,"diagnostic.json":diagnostic})
    directory = vault/"anonymous"
    directory.mkdir(mode=0o700,exist_ok=True)
    need(directory.is_dir() and not directory.is_symlink(),"destination")
    proofs = {}
    for name,item in files.items():
        raw = wire(item)
        proofs[name] = digest(raw)
        protect(directory/name,raw)
    index = dict(plan=w.PLAN,prompt=w.TEXT,source=BLIND,files=proofs)
    protect(directory/"evidence.json",wire(index))
    need({p.name for p in directory.iterdir()}==set(files)|{"evidence.json"},"extra files")
    return digest(wire(index))


if __name__=="__main__":
    need(len(sys.argv)==2,"usage")
    report,diagnostic = inspect(Path(sys.argv[1]))
    print(report["resources"]["total"])
    for label,obj in diagnostic["conditions"].items():
        print(label,obj["submitted"]["positive"],"positive directional contrasts")
