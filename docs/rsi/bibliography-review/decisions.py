"""Summarize the fixed reading and writing budgets and realized decision paths."""
from collections import Counter

import check_path
import episodes as e
import learning as l
import upper_review
import writing as w
from tally import digest, wire, need

BASES = ("count","pairs","breadth","best","freq","cosine","jaccard","focus","recent",
         "peak","affinity","rare","ridge-0.0001","ridge-0.001","ridge-0.01")


def ratio(x,n):
    return 100*x/n if n else None


def summarize(rows):
    completed = [r for r in rows if r is not None]
    n = len(rows)
    actions = Counter(e.ACTIONS[r["action"]] for r in completed)
    attempts = sum(actions.values())
    fail = [sum(r["costs"][j]>0 for r in completed) for j in range(6)]
    costs = [sum(r["costs"][j] for r in completed) for j in range(6)]
    total = sum(costs)
    largest = max((max(r["costs"]) for r in completed),default=0)
    benefit = sum(r["realized"] for r in completed)
    oracle = sum(max(0,*[sum(r["prefix"][1:h+1]) for h in range(1,4)]) for r in completed)
    need(total+benefit==oracle,"payoff accounting")
    return dict(scheduled=n,offers=attempts,actions={k:actions[k] for k in e.ACTIONS},
                reached=[attempts,attempts-actions["refuse"],actions["retain"]+actions["restore"]],
                shadow_yes=[sum(r["votes"][j] for r in completed) for j in range(3)],
                costs=costs,errors=fail,worst=largest,worst_share=largest/total if total else None,
                realized=benefit,oracle=oracle,loss=total,scheduled_gain=e.display(benefit,4*n) if n else None,
                conditional_gain=e.display(benefit,4*attempts) if attempts else None)


def path_report(path):
    result = summarize(path)
    actual = sum(sum(r["base"]) for r in path)
    offered = sum(sum(r["own"]) for r in path)
    used = sum(sum(r["own"][1:1+r["action"]])-sum(r["base"][1:1+r["action"]]) for r in path)
    return dict(**result,reference_hits=actual,forced_hits=offered,realized_hits=actual+used,
                ties=sum(sum(r["cutoff_ties"]) for r in path))


def baselines(blocks):
    slots = sum(r["questions"] for r in blocks)*5
    hidden = sum(r["hidden"] for r in blocks)
    hits = [sum(r["raw"][i] for r in blocks) for i in range(15)]
    return dict(slots=slots,hidden=hidden,coverage=sum(r["available"] for r in blocks),
                reachable=sum(r["reachable"] for r in blocks),
                empty_hidden=sum(r["empty_hidden"] for r in blocks),
                uniform_hits=sum(r["uniform"] for r in blocks),
                ranking={name:dict(hits=v,per100=ratio(v,slots),recall_percent=ratio(v,hidden),
                                  ties=sum(r["ties"][j] for r in blocks))
                         for j,(v,name) in enumerate(zip(hits,BASES,strict=True))})


def checked_paths(history):
    known = {l.fingerprint(l.START):l.START}
    summaries = []
    for record in history:
        for arm,lines in record["decisions"].items():
            for row in lines:
                t = row["program"]
                if t is not None:
                    known[l.fingerprint(t)] = t
        result = {}
        for key,path in record["paths"].items():
            check_path.verify(known[key],path,record["blocks"][0]["questions"])
            result[key] = path_report(path)
        summaries.append(result)
    return summaries


def arm_stats(record,arm,alternative):
    offers = record["decisions"][arm]
    control = record["paths"]
    cost = []
    parent = []
    fallback = []
    candidates = []
    paths = []
    for row in offers:
        original = control[row["parent"]]
        proposed = control[l.fingerprint(row["program"] or l.START)]
        parent.append(sum(r["realized"] for r in original)/(4*len(original)*l.UNIT))
        if row["program"] is not None:
            cost.extend(proposed)
        else:
            cost.extend([None]*len(proposed))
        fallback.extend(proposed)
        candidates.append(e.display(sum(sum(r["prefix"]) for r in proposed),4*len(proposed)))
        paths.append(l.fingerprint(row["program"] or l.START))
    upper = {name:summarize([r[name] for r in alternative[arm]]) for name in ("actual","fixed","adaptive")}
    return dict(status=dict(Counter(r["status"] for r in offers)),upper=upper,paths=paths,
                starting_gain=parent,forced_gain=candidates,
                realized_over_reference=(sum(parent)+upper["actual"]["realized"]/(4*l.UNIT))/len(parent),
                submitted=summarize(cost),submitted_with_fallback=summarize(fallback))


def development(records):
    verdict = upper_review.replay(records)
    profiles = checked_paths(records)
    result = []
    for record,upper,paths in zip(records,verdict,profiles,strict=True):
        stats = {}
        if paths:
            for arm in w.ARMS:
                stats[arm] = arm_stats(record,arm,upper)
        result.append(dict(panel=record["panel"],paths=paths,arms=stats,
                           baselines=baselines(record["blocks"])))
    return result


def thin(original,small):
    need(small["prior"]==digest(wire(original)),"counterfactual binding")
    results = {}
    for arm in w.ARMS:
        moves = [[0]*4 for _ in range(4)]
        taken = []
        for old,new in zip(original["decisions"][arm],small["decisions"][arm],strict=True):
            need(all(new[k]==old[k] for k in ("program","parent","status")),"offer identity")
            taken.append(new["upper"])
            if old["upper"] is not None:
                moves[old["upper"]["action"]][new["upper"]["action"]] += 1
                need(old["upper"]["cuts"]==new["upper"]["cuts"],"changed prior")
            else:
                need(new["upper"] is None,"added offer")
        results[arm] = dict(transitions=moves,summary=summarize(taken))
    return results


def aggregate(records):
    upper_review.replay(records)
    result = {}
    for a in w.ARMS:
        upper_votes = []
        lower_by_year = []
        for rec in records:
            lower = []
            for row in rec["decisions"][a]:
                upper_votes.append(row["upper"])
                if rec["paths"]:
                    if row["program"] is not None:
                        lower.extend(rec["paths"][l.fingerprint(row["program"])])
                    else:
                        lower.extend([None]*(len(rec["blocks"])//4))
            lower_by_year.append(summarize(lower))
        result[a] = dict(upper=summarize(upper_votes),by_year=lower_by_year)
    # Arms sharing G1 must never be pooled as independent replicates.
    return result
