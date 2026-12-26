"""Predeclared attribution checks and accounting from the signed-off event history."""
from collections import Counter
from scripts.evidence_lab import run_lineage as run, check_lineage as independent

ARMS=run.ARMS
PATHS=range(1,13)
COUNTERS=("total_tokens","input_tokens","output_tokens","cached_input_tokens",
          "reasoning_output_tokens","actual_model","cost_usd","seconds","version")


def accounting(rows):
    n=len(rows)
    numeric=("total_tokens","input_tokens","output_tokens","cached_input_tokens",
             "reasoning_output_tokens","seconds")
    totals={k:sum(r[k] for r in rows if r.get(k) is not None) for k in numeric}
    totals["seconds"]=round(totals["seconds"],3)
    outcomes=Counter(r.get("error") or "valid" for r in rows)
    return dict(slots=n,outcomes=dict(outcomes),known=totals,
                missing={k:sum(r.get(k) is None for r in rows) for k in COUNTERS},
                reconnections=sum(r.get("reconnections") or 0 for r in rows),
                https_fallbacks=sum(bool(r.get("https_retry")) for r in rows),
                versions=dict(Counter(str(r.get("version")) for r in rows)),
                actual=dict(Counter(str(r.get("actual_model")) for r in rows)))


def changed(event,component):
    if event["proposal"] is None:
        return False
    keys=("gate",) if component=="gate" else ("generate","mass","trial","review")
    return any(event["before"][k]!=event["proposal"][k] for k in keys)


def shadow(event,component,generation):
    rows=event["scores"]
    if component=="gate":
        rows=[r["supervision"] for r in rows]
    a,b,c=[r["saving"] for r in rows]
    ref=independent.gate(run.policy.BASE_GATE,a,b)
    actual=event["gate_action"] if component=="gate" else event["action"]
    if event["error"]:
        run.check(actual=="failed","Missing failure")
    else:
        run.check(actual==independent.gate(event["gate"],a,b),"Shadow mismatch")
    action=actual if not event["error"] else "R"
    material=changed(event,component) and ((ref=="A")!=(action=="A"))
    reward={"A":sum(b)+sum(c),"R":0,"W":sum(b)}
    # Portfolio sums use one mean per group. A gate window contains
    # two groups per period per earlier offer.
    scale=16*run.TRADE*100
    if component=="gate":
        scale*=2*(generation-1)
    return dict(component=component,actual=actual,fixed=ref,
                differs=bool(not event["error"] and ref!=action),
                different_inheritance=material,
                saving_per_period=(reward[action]-reward[ref])/(2*scale),
                saving_last=(int(action=="A")-int(ref=="A"))*sum(c)/scale,
                terminal_error=bool(sum(c)<0 if action=="A" else sum(c)>0),
                regret=(max(reward.values())-reward[action])/(2*scale))


def summarize(ledger):
    h=ledger["histories"]
    calls=ledger["usage"]
    logical={}
    valid=True
    frequency={}
    for arm in ARMS:
        rows=[]
        counts=[]
        for g in range(5):
            batch=[h[f"{p}-{arm}"][g] for p in PATHS]
            call_batch=[calls[e["slot"]] for e in batch]
            rows.extend(call_batch)
            counts.append(dict(g=g+1,usage=accounting(call_batch),
                     search=dict(Counter(e["action"] for e in batch)),
                     gate=dict(Counter(e["gate_action"] for e in batch)),
                     changed_gate=sum(changed(e,"gate") and e["gate_action"] in ("initialize","A")
                                      for e in batch),
                     changed_search=sum(changed(e,"search") and e["action"] in ("initialize","A")
                                        for e in batch)))
            valid &= sum(e["error"] is None for e in batch)>=10
        logical[arm]=accounting(rows)
        frequency[arm]=counts
    comparisons=[]
    exposed=set()
    for p in PATHS:
        steps=h[f"{p}-adaptive"]
        fixed=h[f"{p}-fixed"]
        for g in range(2,6):
            e=steps[g-1]
            contrast=[shadow(e,k,g) for k in ("search","gate")]
            changed_state=any(record["different_inheritance"] for record in contrast)
            can_follow=g<5
            new_prompt=can_follow and steps[g]["slot"]!=fixed[g]["slot"]
            new_program=bool(new_prompt and steps[g]["proposal"] and fixed[g]["proposal"]
                             and steps[g]["proposal"]!=fixed[g]["proposal"])
            joint=bool(changed_state and new_program)
            if joint:
                exposed.add(p)
            comparisons.append(dict(path=p,generation=g,components=contrast,
                different_inheritance=changed_state,has_following_round=can_follow,
                different_next_prompt=new_prompt,different_next_program=new_program,
                exposed=joint))
    links=Counter(e["slot"] for chain in h.values() for e in chain)
    run.check(set(calls)==set(links) and sum(links.values())==240,"Lost physical slots")
    return dict(physical=accounting(list(calls.values())),logical=logical,
                sharing={str(k):v for k,v in Counter(links.values()).items()},
                frequencies=frequency,exposed_paths=sorted(exposed),shadow=comparisons,
                delivery_requirement=bool(valid),exposure_requirement=len(exposed)>=8)
