"""Evaluate frozen generations on the same articles, including refused offers."""
from __future__ import annotations
import numpy as np

import evolution as e
import decisions as d
from support import journals, s, CONTROL, policies, regression, source_rows

AXES = ("edit","policy")
ROUNDS = range(1,e.GENS+1)
PATHS = range(1,e.PATHS+1)
LINEAGES = ("real","rotated","masked","fixed")


def programs(ledger, arm, g, kind):
    if kind not in ("installed","offered") or g not in ROUNDS or arm not in e.ARMS:
        raise ValueError("Unknown checkpoint")
    rows = [ledger["history"][f"{p}-{arm}"][g-1] for p in PATHS]
    return [x["installed"] if kind=="installed" else x["child"] or x["parent"] for x in rows]


def paired_gains(rows, bank):
    return np.stack([s.improvements(s.edit(program,rows[:,:2]),rows[:,2:]) for program in bank])


def effects(gain, action, counts):
    return dict(edit=journals(gain[...,4:].mean(-1)/d.UNIT,counts),
                policy=journals(d.value(gain,action),counts))


def budgets(panel, target):
    full = source_rows(panel,target)
    quarters = np.asarray(panel["quarters"][target],dtype=np.int64)
    if quarters.shape!=(len(full),4,3,2):
        raise ValueError("Feedback split")
    return full,tuple(np.concatenate([quarters[:,i:i+2],full[:,2:]],axis=1) for i in (0,2))


def summarize_effects(scores, counts):
    return {k:dict(mean=float(x.mean()),per_path=x.mean(-1).tolist(),
                   per_paper=float(np.average(x,weights=counts,axis=-1).mean()))
            for k,x in scores.items()}


def references(rows, counts, fitted):
    bank = {k:dict(s.DEFAULT,edit=v) for k,v in CONTROL.items()}
    bank.update({"grid_"+key:entry["program"] for key,entry in fitted["grid"].items()})
    gains = [s.apply(item,rows)[1] for item in bank.values()]
    alt = regression(fitted["regression"],rows[:,:2])
    gains.append(s.improvements(alt,rows[:,2:]))
    v = np.stack(gains)
    pay = effects(v,s.decide(s.DEFAULT,v[...,:2],v[...,2:4]),counts)
    return {k:{m:x[i] for m,x in pay.items()} for i,k in enumerate([*bank,"regression"])}


def learning_curve(development, seed, target, rows, counts, full):
    """Fit the same fixed procedures on each cumulative development prefix."""
    all_stats = references(rows,counts,full)
    curves = {}
    for g in ROUNDS:
        if g==e.GENS:
            scores = [all_stats]*e.PATHS
        else:
            scores = []
            for p in PATHS:
                # Use canonical journal order within every prefix, as for the full fit.
                n = len(development["blocks"])
                order = sorted(range(n),key=lambda i:e.rank("order",seed,p,i))
                indices = sorted(order[:g*n//e.GENS])
                limits = np.cumsum([0]+development["blocks"])
                ids = np.concatenate([np.arange(limits[j],limits[j+1]) for j in indices])
                fitted = policies(source_rows(development,target)[ids],
                                  [development["blocks"][j] for j in indices])
                scores.append(references(rows,counts,fitted))
        for key in ("grid_offer","grid_deploy","regression"):
            curves[key,g] = {m:np.stack([v[key][m] for v in scores]) for m in AXES}
    return all_stats,curves


def _primary(checkpoints, small, references, curves):
    pairs = {}
    for axis,rule in zip(AXES,("grid_offer","grid_deploy")):
        def score(g,arm="real",kind="installed"):
            return checkpoints[arm,g,kind][axis]
        def offer(g,arm="real"):
            return score(g,arm,"offered")
        def gap(g,arm):
            return (offer(g)+offer(g,"repeat"))/2-offer(g,arm)
        first,mid,last = score(1),score(3),score(5)
        step = last-mid
        accel = (last-2*mid+first)/2
        prefix = axis+"/"
        values = {"G5-G1":last-first, "G5-G3":step, "G5-zero":last,
                  "acceleration":accel, "offered_G5-G1":offer(5)-offer(1),
                  "offered_G5-G3":offer(5)-offer(3),
                  "six_G5-G1":small[5][axis]-small[1][axis],
                  "dose_G1":first-small[1][axis], "dose_G5":last-small[5][axis],
                  "extra_feedback":last-first-(small[5][axis]-small[1][axis])}
        for g in range(2,6):
            values[f"G{g}-G{g-1}"] = score(g)-score(g-1)
        for arm in ("rotated","masked","fixed"):
            values["G5-"+arm] = last-score(5,arm)
            values["late-"+arm] = step-(score(5,arm)-score(3,arm))
            values["acceleration-"+arm] = accel-(score(5,arm)-2*score(3,arm)+score(1,arm))/2
        for arm,start in (("same",2),("hidden",3)):
            values["matched-"+arm] = gap(5,arm)
            values["matched_growth-"+arm] = gap(5,arm)-gap(start,arm)
        for alg in (rule,"regression"):
            values["G5-"+alg] = last-references[alg][axis]
            values["late-"+alg] = step-(curves[alg,5][axis]-curves[alg,3][axis])
            values["offered_G5-"+alg+"_G4"] = offer(5)-curves[alg,4][axis]
        pairs.update({prefix+k:v for k,v in values.items()})
    return pairs


def common_challenges(ledger,rows,counts):
    """Swap judges while keeping edits and all journals invariant."""
    gate = {g:programs(ledger,"real",g,"installed") for g in ROUNDS}
    bank = dict(quarter=[s.DEFAULT]*e.PATHS,initial=gate[1],final=gate[5],
                submitted=programs(ledger,"real",5,"offered"))
    pairs, report = {},{}
    for label,offers in bank.items():
        gains = paired_gains(rows,offers)
        acts = {g:d.judge(v,gains) for g,v in gate.items()}
        acts["default"] = d.judge(bank["quarter"],gains)
        report[label] = {str(g):d.summary(gains,v,counts) for g,v in acts.items()}
        report[label]["changes"] = d.change_summary(gains,acts[1],acts[5],counts)
        if label=="quarter":
            covered = d.summary(gains[:1],acts["default"][:1],counts)
            report[label]["support"] = min(r[u+"_journals"] for r in covered["decisions"].values()
                                            for u in ("positive","negative"))
        final = d.value(gains,acts[5])
        for g in (1,3,"default"):
            pairs[f"judge/{label}/G5-{g}"] = journals(final-d.value(gains,acts[g]),counts)
        b,c,_,_ = d.components(gains,acts[5])
        pairs[f"judge/{label}/withdraw"] = journals(final-(acts[5]>0)*(b+c)/2,counts)
    return pairs,report


def evaluate(panel, ledger, target, fitted, curves=None):
    rows,short = budgets(panel,target)
    n = panel["blocks"]
    base = references(rows,n,fitted)
    # Supplying no learning curve is for sensitivity summaries only.
    track,brief,small,metrics = {},{},{},{}
    for arm in e.ARMS:
        for g in ROUNDS:
            for kind in ("installed","offered"):
                if arm not in LINEAGES and kind=="installed":
                    continue
                bank = programs(ledger,arm,g,kind)
                gains = paired_gains(rows,bank)
                actions = d.judge(bank,gains)
                key = f"{arm}/{kind}/G{g}"
                pay = effects(gains,actions,n)
                track[arm,g,kind] = pay
                brief[key] = summarize_effects(pay,n)
                if arm in LINEAGES:
                    metrics[key] = d.summary(gains,actions,n)
                if arm=="real" and kind=="installed":
                    results = []
                    for subset in short:
                        gain = paired_gains(subset,bank)
                        results.append(effects(gain,d.judge(bank,gain),n))
                    small[g] = {m:(results[0][m]+results[1][m])/2 for m in AXES}
                    brief["six/G"+str(g)] = summarize_effects(small[g],n)
    parent = np.asarray(panel["parents"][target])
    loss = dict(policy=float(journals(parent[:,2:].mean(-1),n).mean()/1e9),
                edit=float(journals(parent[:,4:].mean(-1),n).mean()/1e9))
    ref = {k:{a:float(x.mean()) for a,x in scores.items()} for k,scores in base.items()}
    pairs,common = common_challenges(ledger,rows,n)
    report = dict(parent=loss,reference=ref,trajectory=brief,decisions=metrics,common=common)
    if curves is not None:
        pairs.update(_primary(track,small,base,curves))
        report["learning_curves"] = {f"{a}/G{g}":summarize_effects(v,n)
                                     for (a,g),v in curves.items()}
    else:
        for axis in AXES:
            for g in (1,3):
                pairs[f"{axis}/G5-G{g}"] = (track["real",5,"installed"][axis]
                                            -track["real",g,"installed"][axis])
    report["effects"] = {k:dict(mean=float(x.mean()),per_paper=float(np.average(x,axis=1,weights=n).mean()))
                         for k,x in pairs.items()}
    return pairs,report
