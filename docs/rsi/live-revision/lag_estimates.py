"""Prespecified panel contrasts and deletion checks."""
from fractions import Fraction as Q
import json

from lag_transfer import avg, STAGES
from loop import SEQS, ARMS, BASE
from diagnostics import MODES
from reader import digest, save, wire

MARGIN = Q(10)


def estimates(data, keep, seqs, weights="value"):
    items = [data["panels"][j] for j in keep]
    counts = [r["denominator"] if weights=="weighted" else 1 for r in items]

    def pool(get):
        return sum(n*Q(get(p)[weights]) for n,p in zip(counts,items,strict=True))/sum(counts)

    table = {family+"-"+k:pool(lambda r:r[family][k]) for family in ("gates","forecasts")
             for k in items[0][family]}
    scores = {}
    for arm in ARMS:
        for g in range(6):
            keys = [data["paths"][f"{s}-{arm}"][g] for s in seqs]
            record = {m:avg(pool(lambda p:p["rules"][k]["results"][m]) for k in keys) for m in MODES}
            for m in ("cold","reassigned"):
                record["over_"+m] = record["full"]-record[m]
            scores[f"{arm}{g}"] = record
    result = {}
    for a,b in ((1,3),(3,5)):
        for k in ("full","over_cold","over_reassigned"):
            result[f"{a}-{b}-{k}"] = scores[f"linked{b}"][k]-scores[f"linked{a}"][k]
    final = scores["linked5"]["full"]
    for arm in ("masked","reassigned"):
        result["vs-"+arm] = final-scores[arm+"5"]["full"]
    for label,base in table.items():
        result["vs-"+label] = final-base
    return dict(comparators=table,scores=scores,differences=result)


def stringify(data):
    if isinstance(data,dict):
        return {k:stringify(v) for k,v in data.items()}
    return str(data)


def sensitivity(data,panels,seqs):
    variants = {"panels":[],"sequences":[]}
    if len(panels)>1:
        for j in panels:
            ids = [k for k in panels if j!=k]
            variants["panels"].append(estimates(data,ids,seqs)["differences"])
    for j in seqs:
        ids = [k for k in seqs if j!=k]
        variants["sequences"].append(estimates(data,panels,ids)["differences"])
    minima = {k:{label:min(x[label] for x in rows) for label in rows[0]} if rows else {}
              for k,rows in variants.items()}
    failures = {k:sorted(name for name,x in v.items() if x<=0) for k,v in minima.items()}
    return dict(minimum=stringify(minima),nonpositive=failures,
                robust=all(minima.values()) and not any(failures.values()))


def evidence(data):
    """Count only panels with nonzero candidate returns affected by the stage."""
    support = {}
    for g in (1,3,5):
        for mode in MODES[1:]:
            affected = {k:set() for k in STAGES}
            switches = {k:dict(changes=0,help=0,harm=0) for k in STAGES}
            errors = {"missed":0,"harmful_trial":0,"premature":0,"harmful_keep":0}
            windows = {"help":0,"harm":0}
            for p,r in enumerate(data["panels"]):
                for s in SEQS:
                    key = data["paths"][f"{s}-linked"][g]
                    rule = r["rules"][key]
                    changes = rule["comparisons"][mode]
                    for kind in errors:
                        errors[kind] += rule["results"]["full"]["losses"][kind]
                    for kind in windows:
                        windows[kind] += changes["windows_"+kind]
                    for stage in STAGES:
                        counts = changes[stage]
                        if counts["help"] or counts["harm"]:
                            affected[stage].add(p)
                        for k in switches[stage]:
                            switches[stage][k] += counts[k]
            support[f"{g}-{mode}"] = dict(panels={k:len(v) for k,v in affected.items()},
                                        switches=switches,windows=windows,errors=errors)
    return support


def summarize(data):
    n = len(data["panels"])
    panels = range(n)
    checks = {k:estimates(data,panels,SEQS,k) for k in ("value","weighted")}
    values = checks["value"]
    gaps = sorted(k for k,v in values["differences"].items() if v<MARGIN)
    stable = sensitivity(data,panels,SEQS)
    bound = avg(Q(x["ceiling"]) for x in data["panels"])
    best = max(values["comparators"].values())
    return dict(input=digest(wire(data)),panels=n,scored=sum(r["denominator"] for r in data["panels"]),
                bound=str(bound),headroom=str(bound-best),estimates=stringify(checks),below_margin=gaps,
                deletion=stable,support=evidence(data),enough_panels=n>=8,
                encouraging=n>=8 and not gaps and stable["robust"])


if __name__=="__main__":
    out = summarize(json.loads((BASE/"lag_transfer.json").read_bytes()))
    save(BASE/"lag_estimates.json",out)
    print("panels",out["panels"],"scored",out["scored"],"encouraging",out["encouraging"])
    print("oracle",float(Q(out["bound"])),"headroom",float(Q(out["headroom"])))
    obs = out["estimates"]["value"]
    for g in range(6):
        print(g,{k:round(float(Q(v)),5) for k,v in obs["scores"]["linked"+str(g)].items()})
    print({k:round(float(Q(v)),5) for k,v in obs["comparators"].items()})
