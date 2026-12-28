"""Replay test groups only after independently reproducing all upgrade decisions."""
from collections import Counter, defaultdict
from functools import lru_cache
import json
from pathlib import Path
from random import Random
import sys

from forecast import ARMS, MODES, sources, forecast, baselines, loss, verified
from access import need, pack, sha
from upgrade import CONTROLS, load_development, prepare, shape

STRATEGIES = (*CONTROLS, "adopt", "approved")
DEN = 2400*6


def per_paper(units, n):
    return round(units*1000/(DEN*n), 9)


@lru_cache(maxsize=2)
def draws(n):
    rng = Random(250631)
    return [tuple(rng.randrange(n) for _ in range(n)) for _ in range(20000)]


def estimate(rows):
    # Each row is one writer's paired differences, columns are support groups.
    n = len(rows[0])
    need(len(rows) == 3 and n >= 20)
    pooled = tuple(map(sum, zip(*rows, strict=True)))
    scale = 3*n
    total = sum(pooled)
    reps = sorted(sum(map(pooled.__getitem__, draw)) for draw in draws(n))
    return dict(gain=per_paper(total, scale),
                ci=[per_paper(reps[j], scale) for j in (500,19499)],
                line=[per_paper(sum(row), n) for row in rows],
                drop=[per_paper(total-x, scale-3) for x in (max(pooled),min(pooled))],
                nonzero=sum(int(v != 0) for v in pooled), group_totals=list(pooled))


def admission(programs, groups):
    counts, contexts = Counter(), defaultdict(set)
    effects = Counter()
    def add(k, j):
        counts[k] += 1
        contexts[k].add(j)
    for key in programs:
        for j, block in enumerate(groups):
            for e,k,costs,actions in forecast(key, block):
                warm,cold,strict,blank,majority,both = actions
                add("exposures", j)
                if e.cold != e.warm:
                    add("warm_agreement_"+str(e.reduced.count(e.warm)), j)
                if majority != strict:
                    add("majority_different", j)
                if blank != strict:
                    add("cold_entry_different", j)
                if strict != both:
                    add("retention_different", j)
                if warm != strict:
                    delta = costs[warm]-costs[strict]
                    kind = "blocked_admission" if not strict else "restored_admission"
                    label = "prevented_error" if delta > 0 else "lost_benefit" if delta < 0 else "tie"
                    add(kind, j)
                    add(label, j)
                    effects[kind] += delta
                    effects[label] += delta
    n = counts["exposures"]
    return dict(counts=dict(counts), groups={k:len(v) for k,v in contexts.items()},
                contributions={k:per_paper(v*6,n) for k,v in effects.items()})


def choice_audit(actions, offers, blocks):
    full = [sum(loss(p,b,"entry") for b in blocks) for p in offers]
    out = {}
    for mode, history in actions.items():
        checks = []
        for action in history:
            ids = action["options"]
            current, active = ids[0], action["stack"][-1]
            optimum = min(full[i] for i in ids)
            delta = full[current]-full[active]
            missed = action["action"] == "reject" and full[active] > optimum
            checks.append(dict(action=action["action"], active=active,
                               bad_switch=delta < 0, missed=missed,
                               gain=per_paper(delta,len(blocks)),
                               regret=per_paper(full[active]-optimum,len(blocks))))
        out[mode] = checks
    return out


def control_changes(decisions):
    out = Counter()
    for line in decisions:
        for real, fake in zip(line["cumulative"], line["shifted"], strict=True):
            out["total"] += 1
            if real["options"] != fake["options"]:
                out["different_history"] += 1
            elif real["winner"] != fake["winner"]:
                out["winner_changed"] += 1
            elif real["action"] != fake["action"]:
                out["veto_only"] += 1
            else:
                out["same_winner_action"] += 1
            if real["stack"][-1] != fake["stack"][-1]:
                out["different_active_index"] += 1
    return dict(out)


def arm_summary(arm, blocks, tracks, review):
    n = len(blocks)
    keys = {}
    judgments, histories = [], []
    for i in range(3):
        approved, offers = tracks[arm,i]
        actions = review[arm,i]
        histories.append(actions)
        judgments.append(choice_audit(actions, offers, blocks))
        for g in range(4):
            for method in MODES:
                keys[method,g,i] = approved[g], method
            for mode in STRATEGIES:
                if mode == "approved":
                    program = approved[g]
                elif mode == "adopt" or not g:
                    program = offers[g]
                else:
                    program = offers[actions[mode][g-1]["stack"][-1]]
                keys[mode,g,i] = program, "entry"
    table = {idx:tuple(loss(k, b, m) for b in blocks) for idx,(k,m) in keys.items()}
    averages = {m:[per_paper(sum(sum(table[m,g,i]) for i in range(3)), n*3)
                   for g in range(4)] for m in MODES+STRATEGIES}

    def contrast(a, ga, b, gb, earlier=None):
        differences = []
        for i in range(3):
            values = [y-x for x,y in zip(table[a,ga,i],table[b,gb,i],strict=True)]
            if earlier is not None:
                values = [v-y+x for v,x,y in zip(values, table[a,earlier,i],
                                                  table[b,earlier,i],strict=True)]
            differences.append(values)
        return estimate(differences)

    safety = {m:contrast("entry",3,m,3) for m in ("warm","cold","cold_entry","majority")}
    learning = {m:contrast("cumulative",3,m,3) for m in STRATEGIES[1:]}
    learning["start"] = contrast("cumulative",3,"cumulative",0)
    slope = {"g"+str(g):contrast("cumulative",g,"cumulative",g-1) for g in (1,2,3)}
    slope.update({m:contrast("cumulative",3,m,3,1) for m in ("recent","shifted")})
    diagnostics = {"original_g3_vs_g0":contrast("warm",3,"warm",0),
                   "original_g3_vs_g2":contrast("warm",3,"warm",2),
                   "calibration":contrast("warm",3,"cold",3)}
    changes = {}
    for mode in STRATEGIES[1:]:
        stats = []
        for g in (1,2,3):
            rules, rows, groups = 0, 0, set()
            for i in range(3):
                a = keys["cumulative",g,i][0]
                b = keys[mode,g,i][0]
                rules += int(a != b)
                for j, block in enumerate(blocks):
                    for x,y in zip(forecast(a,block),forecast(b,block),strict=True):
                        if x[3][2] != y[3][2]:
                            rows += 1
                            groups.add(j)
            stats.append(dict(rules=rules, exposures=rows, groups=len(groups)))
        changes[mode] = stats
    return dict(loss=averages, safety=safety, learning=learning, trend=slope,
                diagnostics=diagnostics, actions=judgments, divergence=changes,
                shifted=control_changes(histories),
                admission=admission([keys["entry",3,i][0] for i in range(3)],blocks))


def evaluation(groups, decisions, tracks):
    blocks = list(map(pack,groups))
    review = {(d["arm"],d["line"]):d["policies"] for d in decisions["decisions"]}
    controls = [per_paper(sum(col),len(groups)) for col in
                zip(*(baselines(group) for group in groups),strict=True)]
    results = {a:arm_summary(a,blocks,tracks,review) for a in ARMS}
    aligned = results["aligned"]
    gates = {topic:all(value["ci"][0] > 0 for value in aligned[topic].values())
             for topic in ("safety","learning","trend")}
    return dict(groups=len(groups), controls=dict(zip(("p","q","prefix_trial"),controls)),
                arms=results, gates=gates)


def evaluate(folder, split_hash, decision_hash):
    sealed = verified(folder/"decisions.lock", decision_hash)
    need(prepare(folder, split_hash) == sealed)
    split, info, _ = load_development(folder, split_hash)
    held = json.loads(verified(folder/"test.json", split["test"]))
    shape(held, info["tasks"], info["groups_per_task"]-12)
    tracks = sources()
    decisions = json.loads(sealed)["learning"]
    results = {}
    for k in info["tasks"]:
        print("Scoring",k,flush=True)
        results[k] = evaluation(held[k], decisions[k], tracks)
    passed = len(results)==2 and all(all(x["gates"].values()) for x in results.values())
    return pack(dict(decisions=decision_hash, results=results, all_gates=passed))


if __name__ == "__main__":
    path = Path(sys.argv[1]).resolve()
    result = evaluate(path, *sys.argv[2:])
    with (path/"results.json").open("xb") as f:
        f.write(result)
    print("Scored", sha(result))
