"""Describe crossed variability. No inferential claim from three writing sequences."""
from fractions import Fraction as Q
from math import ceil
import json

import audit_restore as scalar
import operator_pilot as op
import operator_readout as readout
import refit as f
import restoration
from reader import wire, digest, save
from refit import mean, require

HISTORY = (
    ("one","a47afdde44a3c28cb06bab9382f2dc29935234dfedc7eb0b76350d42b988bd58"),
    ("two","3d3a2cc5f0d47c1868131cbae09eb166b9a2d5ae3df0bddef7ae1acd0a3e28b5"),
)
STAGES = ((1,3),(3,5))


def planning():
    plan = {}
    for comparison,section,contrast,distance,size in (
            ("journal","inference","policy/G5-G1",1,106),
            ("successor","outer_inference","G5-G1",Q(1,10),17)):
        rows = []
        for version,check in HISTORY:
            raw = f.read(f.HERE.parent/"venue-editor"/("results-"+version+".json"))
            require(digest(raw)==check,"assessment source")
            data = json.loads(raw)[section]
            require(data["paths"]==12 and data["journals"]==size,"earlier design")
            stats = data["contrasts"][contrast]
            require(stats["inferable"] and stats["positive"]+stats["negative"]+stats["zero"]==12*size,
                    "older contrast")
            se = Q(str(stats["se"]))
            delta = Q(3242,1000)*se
            rows.append(dict(source=check,estimate=stats["mean"],se=stats["se"],delta=str(delta)))
        k = (max(Q(x["delta"]) for x in rows)/distance)**2
        plan[comparison] = dict(panels=rows,distance=str(distance),multiplier=str(k),
                                paths=ceil(12*k),units=ceil(size*k))
    return plan


def crossed(table):
    rows = len(table)
    cols = len(table[0])
    require(rows>1 and cols>1 and all(len(x)==cols for x in table),"crossed matrix")
    writers = [mean(x) for x in table]
    groups = [mean(x) for x in zip(*table,strict=True)]
    average = mean(writers)
    require(average==mean(groups),"orientation")
    flat = [x for v in table for x in v]
    total = sum((v-average)**2 for v in flat)
    path = cols*sum((v-average)**2 for v in writers)
    block = rows*sum((v-average)**2 for v in groups)
    residual = sum((x-writers[i]-groups[j]+average)**2
                   for i,row in enumerate(table) for j,x in enumerate(row))
    require(total==path+block+residual,"partition")
    def omit(values):
        ensemble = [(sum(values)-x)/(len(values)-1) for x in values]
        return [str(min(ensemble)),str(max(ensemble))]
    return dict(estimate=str(average),positive=sum(x>0 for x in flat),
                negative=sum(x<0 for x in flat),ties=flat.count(0),
                paths=list(map(str,writers)),groups=list(map(str,groups)),
                omit_path=omit(writers),omit_group=omit(groups),
                ss=dict(path=str(path),group=str(block),residual=str(residual),total=str(total)))


def evaluate(read):
    inputs = restoration.Groups()
    other = scalar._followups()
    scores = {}
    for key in read["values"]:
        proposal = read["trees"][key]
        values = scores[key] = {}
        observed = [inputs.outcomes(proposal,i) for i in range(40,50)]
        for m,reference in zip(restoration.core.MODELS,other,strict=True):
            cold = [r[m] for r in observed]
            require(cold==[scalar._single(proposal,g) for g in reference],"independent restart")
            saved = read["values"][key]["full"][m]["groups"]
            require(cold[0]==Q(saved[0][2]),"first group differs")
            values[m] = dict(forced=[v[0] for v in saved],gain=list(map(str,cold)))
    return scores


def compute(read):
    scores = evaluate(read)
    comparisons = {}
    for mode in readout.MODES:
        for model in restoration.core.MODELS:
            for start,end in STAGES:
                for metric in ("gain","forced"):
                    def pair(p,arm):
                        keys = read["paths"][f"{p}-{arm}"][mode]
                        def data(g):
                            return map(Q,scores[keys[g]][model][metric])
                        return [v-u for v,u in zip(data(end),data(start),strict=True)]
                    for control in ("alone","masked","reassigned"):
                        table = []
                        for p in op.SEQS:
                            delta = pair(p,"linked")
                            if control!="alone":
                                delta = [a-b for a,b in zip(delta,pair(p,control),strict=True)]
                            table.append(delta)
                        name = "/".join((mode,model,f"{start}-{end}",metric,control))
                        comparisons[name] = crossed(table)
    require(len(comparisons)==48,"contrast count")
    return dict(plan=digest(f.read(f.HERE/"PRECISION.md")),source=digest(wire(read)),
                planning=planning(),scores=scores,paired=comparisons)


if __name__=="__main__":
    result = compute(json.loads(f.read(f.HERE/"operator_readout.json")))
    save(f.HERE/"precision.json",result)
    print("Checked",len(result["paired"]),"descriptive comparisons.")
