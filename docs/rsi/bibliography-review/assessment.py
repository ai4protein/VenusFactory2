"""Common development diagnostic. Requires five complete verified generations."""
from pathlib import Path
import sys

import baselines
import evaluation as ev
import checkpoints as cp
import diagnostic_trace as trace
import exposure
import interpretation
import release as r
import trajectory as tr
from tally import need, protect, digest, wire

PREVIOUS = "6529fd74ae227bbfb6794b68df901534fea9db49605425ac8baaba5d353b2be8"


def labels(vault,name,gate):
    stage = "diagnostic" if name=="diagnostic" else ("1" if name=="fit" else str(r.PANELS.index(name)+1))
    base = vault/"scoring"
    ticket = r.data(base/f"permit-{stage}.json",None)
    need(ticket["gate"]==gate,"projection authority")
    return r.data(base/(name+".json"),ticket["projections"][name])


def overlap(vault,panels,gate):
    earlier = set()
    report = {}
    combined = []
    first = tr.permissions(vault,1)
    for name in ("fit",*r.PANELS):
        pairs = labels(vault,name,first if name=="fit" else tr.permissions(vault,r.PANELS.index(name)+1))
        ordered = [pairs[str(i)] for b in panels[name] for i in b]
        report[name],_ = interpretation.concentrate(ordered,earlier)
        earlier.update(i for items in ordered for i in items)
        combined.extend(ordered)
    pairs = labels(vault,"diagnostic",gate)
    blocks = panels["diagnostic"]
    ordered = [[pairs[str(k)] for k in b] for b in blocks]
    held = [items for b in ordered for items in b]
    report["diagnostic"],modal = interpretation.concentrate(held,earlier)
    combined.extend(held)
    report["all"],_ = interpretation.concentrate(combined)
    n = len(ordered)//2
    seen = {k for b in ordered[:n] for row in b for k in row}
    report["second_half"],_ = interpretation.concentrate(
        [items for b in ordered[n:] for items in b],seen)
    return report,modal


def conditions(vault,gate,most,fitted):
    base = fitted["reference"]
    def sample():
        return ev.examples(vault,"diagnostic",gate)
    main = ev.panel(sample(),fitted["slopes"],base)
    yield "original",main,base,None

    def remove_credit():
        for b,table,hidden in sample():
            yield b,table,hidden-{most}

    questions,summary = ev.panel(remove_credit(),fitted["slopes"],base)
    for edited,old in zip(summary,main[1],strict=True):
        edited["excluded_credit"] = old["hidden"]-edited["hidden"]
        edited["hidden"] = old["hidden"]
        edited["empty_hidden"] = old["empty_hidden"]
    yield "popularity",(questions,summary),base,None

    previous,_ = exposure.masked(vault)
    train = labels(vault,"fit",tr.permissions(vault,1))
    target = labels(vault,"diagnostic",gate)
    def fit_rows():
        return exposure.examples(vault,"fit",train,PREVIOUS,previous)
    slopes = baselines.fit((t,h) for _,t,h in fit_rows())
    _,audit = ev.panel(fit_rows(),slopes)
    ref = baselines.select([sum(a["raw"][i] for a in audit) for i in range(15)])
    def alternate():
        return exposure.examples(vault,"diagnostic",target,PREVIOUS,previous)

    _,control = ev.panel(alternate(),fitted["slopes"],base)
    original = sum(b["raw"][base] for b in control)
    yield "prior_removed",ev.panel(alternate(),slopes,ref),ref,dict(
        fit=audit,slopes=[list(s) for s in slopes],previous_reference=base,previous_hits=original)


def evaluate(vault):
    gate = tr.permissions(vault,5,diagnostic=True)
    _,history,chain,_ = tr.advance(vault,5)
    _,_,schedule = r.inputs(vault)
    dependence,most = overlap(vault,schedule,gate)
    fit = r.data(tr.snapshot(vault,1),None)["fitted"]
    output = dict(gate=gate,chain=chain,exposure=PREVIOUS,overlap=dependence,conditions={})
    for name,(panel,summary),ref,other in conditions(vault,gate,most,fit):
        measures = dict(blocks=summary,reference=ref,alternative=other)
        if panel:
            result,table = trace.record(panel,history)
            protect(vault/f"rank-trace-{name}.json",wire(table))
            measures["trace"] = digest(wire(table))
            measures.update(submitted=interpretation.analyze(result,"submitted"),
                            installed=interpretation.analyze(result,"installed"))
            raw = wire(result)
            measures["counterfactuals"] = digest(raw)
            protect(vault/f"contrasts-{name}.json",raw)
        output["conditions"][name] = measures
        print(name,digest(wire(measures)),flush=True)
    protect(vault/"diagnostic-report.json",wire(output))
    return output


if __name__=="__main__":
    need(len(sys.argv)==2,"diagnostic")
    evaluate(Path(sys.argv[1]))
