"""Describe opportunities to revise the update algorithm, conditional on delivery."""
from __future__ import annotations

from collections import Counter
from statistics import median

from scripts.evidence_lab import run_feedback_operator as run


def totals(values):
    names=("input_tokens","output_tokens","cached_input_tokens","reasoning_output_tokens",
           "total_tokens","reconnections","https_retry","actual_model","cost_usd")
    return dict(n=len(values),missing={k:sum(x.get(k) is None for x in values) for k in names},
                known={k:sum(x.get(k) or 0 for x in values) for k in names[:-2]},
                success=sum(not x["error"] for x in values),
                errors=dict(Counter(x["error"] for x in values if x["error"])),
                elapsed_median=median(x["seconds"] for x in values),
                versions=dict(Counter(x.get("version") or "unknown" for x in values)))


def classify(action,c):
    if action=="accept" and c<0:
        return "false_accept"
    if action in ("rollback","reject") and c>0:
        return "false_"+action
    return None


def audit(ledger):
    rows, usage = ledger["histories"], ledger["usage"]
    if set(usage)!={f"g{g}-p{c}" for g in run.ROUNDS for c in run.PATHS}:
        raise ValueError("Incomplete delivery record")
    events, generations, first = [], [], Counter()
    for g in run.ROUNDS:
        actions, errors, counts = Counter(),Counter(),Counter()
        visited=[]
        for c in map(str,run.PATHS):
            path=rows[c]
            row=path[g-1]
            slot=row["slot"]
            if slot!=f"g{g}-p{c}" or usage[slot]["error"]!=row["error"]:
                raise ValueError("Wrong proposal")
            visited.append(usage[slot])
            action=row["action"]
            actions[action]+=1
            delivered=not row["error"]
            changed=row["retained"]!=row["before"]
            counts["changed"]+=changed
            counter=row["savings"]
            if g>1 and delivered:
                counts["post_initial_parent"]+=row["before"]!=path[0]["retained"]
                counts["distinct"]+=row["proposal"]!=row["before"]
                counts["different_c"]+=counter[2]!=0
            if g>1 and changed:
                counts["later_delivery"]+=any(not e["error"] for e in path[g:])
                counts["new_on_next_batch"]+=g<5
            err=classify(action,counter[2])
            if not err:
                continue
            errors[err]+=1
            a,b,final=counter
            values={"reject":0,"rollback":b,"accept":b+final}
            value=values[action]
            later=path[g:]
            successor="end"
            if later:
                nxt=later[0]
                if nxt["error"]:
                    successor="failed"
                elif nxt["retained"]==nxt["before"]:
                    successor="unchanged"
                elif not any(not e["error"] for e in later[1:]):
                    successor="changed_without_later_delivery"
                else:
                    successor="changed_before_later_delivery"
            first[successor]+=1
            events.append(dict(path=int(c),generation=g,error=err,action=action,
                               savings=counter,chosen=value,best=max(values.values()),
                               regret_pp=(max(values.values())-value)/(2*200*2304),
                               immediate=successor))
        generations.append(dict(generation=g,actions=dict(actions),errors=dict(errors),
                                counts=dict(counts),delivery=totals(visited)))
    return dict(delivery=totals(list(usage.values())),generations=generations,
                after_error=dict(first),events=events,
                note="Each A/B/C saving is summed over 2,304 two-period decisions in basis points. "
                     "Terminal error labels ignore trial cost. Regret is per period of B and C. "
                     "Updates are evaluated on new ranking decisions, including when a later proposal "
                     "is missing. A different parameter vector need not induce a different choice.")
