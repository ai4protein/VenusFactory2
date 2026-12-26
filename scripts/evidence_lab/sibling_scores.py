"""Matched assessment of sibling revisions. No network, prompts or deployment."""
from __future__ import annotations

from collections import Counter
from fractions import Fraction
import numpy as np

from agent.scientist.evidence_lab import sibling as policy
from scripts.evidence_lab import run_sibling as run, sibling_panels as panels

ARMS = run.prompt.ARMS
PATHS = range(1, 13)
GENS = range(1, 6)
check = run.check


def rules(ledger, arm, g, submitted):
    events = [ledger["histories"][f"{p}-{arm}"][g-1] for p in PATHS]
    return [(item["proposal"] or item["parent"]) if submitted else item["retained"]
            for item in events]


def programs(specs, rows, option=True):
    check(len(specs)==12,"Need twelve matched paths")
    return np.stack([policy.decide(rule, rows, option=option) for rule in specs])


def totals(rows, actions):
    mats = np.broadcast_to(rows,(12,*rows.shape))
    return policy.gains(mats, actions).sum(axis=-1)


def final_scores(specs, rows, unit):
    """Compute marginal interventions holding the other gate fixed."""
    act = programs(specs,rows)
    enter = act > 0
    stay = np.stack([policy.retention(rule,rows[..., :5]) for rule in specs])
    b = rows[..., 3:5].sum(axis=-1)
    c = rows[..., 5:].sum(axis=-1)
    actual = -int(((act==1)*c).sum())
    counts = enter.sum(axis=-1)
    trials = (enter*c).sum(axis=-1)
    drops = (act==1).sum(axis=-1)
    # Randomly withdrawing the observed number without replacement gives this expectation.
    reference = sum(Fraction(int(x)*int(y),int(n)) for x,y,n in
                    zip(drops.flat,trials.flat,counts.flat,strict=True) if n)
    refusal = -int(((act==0)*(b+(stay>0)*c)).sum())
    denom = 4*unit*act.size
    reverse = programs(specs,-rows)
    check(not ((act==2)&(reverse==2)).any(),"Both sides retained")
    return dict(refusal=refusal/denom, matched=float((actual+reference)/denom),
                withdrawal=actual/denom, denial_total=refusal, withdrawal_total=actual,
                expected_uniform_credit=[-reference.numerator, reference.denominator],
                actions=[int((act==i).sum()) for i in range(3)],
                mistakes=[int(((act==i)&((c<0) if i==2 else (c>0))).sum()) for i in range(3)],
                ties=[int(((act==i)&(c==0)).sum()) for i in range(3)],
                review_zero_by_action=[int(((act==i)&(stay==0)).sum()) for i in range(3)],
                both_trial=int((enter&(reverse>0)).sum()),
                both_refuse=int(((act==0)&(reverse==0)).sum()),
                both_retain=int(((act==2)&(reverse==2)).sum()))


def score(ledger, rows, unit):
    """Report every checkpoint. Scores in packet tables are unscaled integers."""
    check(rows.shape[1:]==(48,7) and 5<=len(rows)<=52, "Broken assessment packet")
    single = unit*4*48
    payoff, final, summaries = {}, {}, {}
    true5 = rules(ledger,"true",5,False)
    b, c = rows[...,3:5].sum(axis=-1), rows[...,5:].sum(axis=-1)
    oracle = np.maximum(0,np.maximum(b,b+c)).sum(axis=-1)
    for g in GENS:
        for arm in ARMS:
            for kind in ("submitted","retained"):
                key = f"{arm}_{kind}_{g}"
                specs = rules(ledger,arm,g,kind=="submitted")
                actions = programs(specs,rows)
                payoff[key] = totals(rows,actions)
                if kind=="retained" and arm=="true":
                    payoff["no_option_"+str(g)] = totals(rows, programs(specs,rows,False))
                    payoff["continue_"+str(g)] = totals(rows, ((actions>0)*2).astype(np.int64))
                    final[g] = final_scores(specs,rows,unit)
    for name,rule in (("fixed",policy.FIXED),("pooled",policy.POOLED),("history",policy.PRIOR)):
        payoff[name] = totals(rows,programs([rule]*12,rows))
    payoff["retain_all"] = totals(rows,np.full((12,len(rows),48),2,dtype=np.int64))
    payoff["refuse_all"] = np.zeros((12,len(rows)),dtype=np.int64)
    for name, value in payoff.items():
        summaries[name] = dict(regret=float((oracle-value).mean()/single),
                               payoff=float(value.mean()/single))
    latest = payoff["true_retained_5"]
    sibling = {g:payoff[f"true_submitted_{g}"]-payoff[f"local_submitted_{g}"] for g in range(2,6)}
    contrast = {k:2*(latest-payoff[ref]) for k,ref in (
        ("since1","true_retained_1"),("since3","true_retained_3"),
        ("sham","sham_retained_5"),("retain_all","retain_all"),
        ("pooled","pooled"),("fixed","fixed"),("withdraw","continue_5"))}
    contrast["sibling"] = 2*sibling[5]
    contrast["growth"] = 2*(sibling[5]-sibling[2])
    reverse = totals(-rows,programs(true5,-rows))-totals(-rows,programs([policy.POOLED]*12,-rows))
    contrast["balanced"] = latest-payoff["pooled"]+reverse
    check(int(contrast["withdraw"].sum()) == 2*final[5]["withdrawal_total"],"Withdrawal sum")
    return dict(packets=len(rows), unit=unit, denominator=single*2, summary=summaries,
                final=final[5], diagnostics={str(k):v for k,v in final.items()},
                effect=[float(sibling[g].mean()/single) for g in range(2,6)],
                contrasts={k:v.tolist() for k,v in contrast.items()},
                packets_by_rule={k:v.tolist() for k,v in payoff.items()})


def deliveries(ledger):
    histories = ledger["histories"]
    submitted, attribution = {}, {}
    for arm in ARMS:
        submitted[arm] = [sum(histories[f"{p}-{arm}"][g-1]["proposal"] is not None for p in PATHS)
                          for g in GENS]
    for p in PATHS:
        accurate, sham, local = (histories[f"{p}-{a}"] for a in ARMS)
        divergence = []
        for j in range(1,5):
            e, f = accurate[j], sham[j]
            check(e["parent"]==local[j]["parent"],"Sibling parent mismatch")
            if (e["parent"]!=f["parent"] and e["slot"]!=f["slot"]
                    and None not in (e["proposal"],f["proposal"]) and e["proposal"]!=f["proposal"]):
                divergence.append(j+1)
        attribution[str(p)] = dict(children=divergence,
                                    distinct_feedback=accurate[-1]["slot"]!=local[-1]["slot"])
    return dict(submitted=submitted, by_path=attribution,
                exposure=sum(bool(x["children"]) for x in attribution.values()),
                distinct=sum(x["distinct_feedback"] for x in attribution.values()))


def usage(ledger):
    counts = ledger["usage"]

    def group(keys):
        entries = [counts[key] for key in keys]
        fields = {}
        for name in ("input_tokens","output_tokens","total_tokens","cached_input_tokens",
                     "reasoning_output_tokens","actual_model","cost_usd","seconds"):
            known = [row[name] for row in entries if row[name] is not None]
            fields[name] = dict(known=sorted(set(known)) if name=="actual_model" else
                                (round(sum(known),6) if known else None), unknown=len(entries)-len(known))
        return dict(n=len(entries),fields=fields,
                    delivery=dict(Counter(x["error"] or "valid" for x in entries)),
                    retries=sum(bool(x["https_retry"]) for x in entries),
                    reconnect_notices=sum(x["reconnections"] or 0 for x in entries))

    logical = {a:[v["slot"] for p in PATHS for v in ledger["histories"][f"{p}-{a}"]] for a in ARMS}
    check(len(counts)==len(set().union(*logical.values())), "Unassigned request")
    return dict(physical=group(sorted(counts)),by_arm={a:group(keys) for a,keys in logical.items()},
                by_generation=[group(x) for x in ledger["order"]])


def conclusions(coverage, records, contrasts):
    passed = {k:[key for key,v in rec.items() if v["passed"]] for k,rec in contrasts.items()}
    criteria = dict(delivered=min(map(min,coverage["submitted"].values()))>=10,
                    separate_feedback=coverage["distinct"]>=10,
                    descendant_exposure=coverage["exposure"]>=8,
                    adjusted=all(len(pass_list)==10 for pass_list in passed.values()),
                    matched=all(rec["final"]["matched"]>0 for rec in records.values()),
                    refusal=all(rec["final"]["refusal"]>0 for rec in records.values()),
                    growth=all(all(b>a for a,b in zip(rec["effect"],rec["effect"][1:]))
                               for rec in records.values()))
    return dict(checks=criteria,passing=passed,joint=all(criteria.values()))


def assess(ledger, data):
    from scripts.evidence_lab import sibling_bootstrap as bootstrap, check_sibling_transfer as independent
    records, comparisons, verified = {}, {}, {}
    check(set(data)=={"topics","codes","2020","2021"}, "Incomplete transfer")
    for key, rows in data.items():
        unit = panels.UNITS[key]
        scores = records[key] = score(ledger,rows,unit)
        verified[key] = independent.verify(ledger,rows,unit,scores)
        differences = {k:np.array(v,dtype=np.int64) for k,v in scores["contrasts"].items()}
        comparisons[key] = bootstrap.intervals(differences, scores["denominator"], key)
    coverage = deliveries(ledger)
    summary = dict(coverage=coverage,usage=usage(ledger),intervals=comparisons,
                   conclusions=conclusions(coverage,records,comparisons),verified=verified)
    return summary,records
