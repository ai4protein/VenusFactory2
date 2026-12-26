"""Evaluate the fixed screening protocol on a complete, locked collection."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
from functools import lru_cache
from io import StringIO
from itertools import permutations
import json
from math import sqrt
from statistics import mean

from . import screen_trials as trials
from .screen_release import read_test
from agent.scientist.evidence_lab import screening as sc

NAMES = (*sc.BASIS, "equal")
# Student t, df 5 (six paired chains), p=0.975 and p=1-0.025/6.
T95, T6 = 2.5705818356363146, 4.219309115883429


def compare(matrix, rule):
    """Return full and leave-one-family-out expected regret on the same pairs.

    Remove a family in all three roles. Outcomes are counted on all possible
    third families even for proposals the gate would refuse.
    """
    n = len(matrix)
    if n < 4:
        raise ValueError("Need at least four families to assess sensitivity")
    events, actions = Counter(), Counter()
    total = 0.0
    removed = [0.0] * n
    pairs = list(permutations(range(len(matrix[0])), 2))
    for a, b in pairs:
        d = [row[b] - row[a] for row in matrix]
        costs = {accept: [max(0., gain) - accept * gain for gain in d] for accept in (0, 1)}
        sums = {k: sum(v) for k, v in costs.items()}
        # Count which evaluations used each family for gate or audit.
        used = {name: [0]*n for name in ("accept", "reject", "rollback")}
        totals = Counter()
        for i, j in permutations(range(n), 2):
            if isinstance(rule, str):
                action = rule
            else:
                action = sc.decision(rule, d[i], d[j])
            accept = int(action == "accept")
            lost = sums[accept] - costs[accept][i] - costs[accept][j]
            total += lost
            removed[i] += lost
            removed[j] += lost
            used[action][i] += 1
            used[action][j] += 1
            totals[action] += 1
        for action, count in totals.items():
            for k in range(n):
                # All remaining occurrences are evaluations on k.
                occurrences = count - used[action][k]
                removed[k] += occurrences * costs[int(action == "accept")][k]
                events[sc.mistake(action, d[k])] += occurrences
                actions[action] += occurrences
    denom = len(pairs) * n * (n-1) * (n-2)
    if sum(events.values()) != denom:
        raise ValueError("Incomplete panel")
    loo = [(total - value) / (len(pairs) * (n-1) * (n-2) * (n-3)) for value in removed]
    return dict(regret=[total / denom, *loo], events=dict(events), actions=dict(actions))


def delete_means(values):
    return [mean(values), *((sum(values) - v)/(len(values)-1) for v in values)]


def jackknife(values):
    return (len(values)-1)/len(values)*sum((x-mean(values))**2 for x in values)


def stats(series, *, primary=False):
    """One vector of full and delete-family estimates per chain, magnitude in pp."""
    families = [mean(column)*100 for column in zip(*series, strict=True)]
    chains = [v[0]*100 for v in series]
    if len(chains) != 6 or len(families) < 7:
        raise ValueError("Degrees of freedom changed")
    point, *sens = families
    c = jackknife(delete_means(chains)[1:])
    f = jackknife(sens)
    se = sqrt(f + c)
    interval = lambda t: [point-t*se, point+t*se]
    result = dict(pp=point, family_se=sqrt(f), chain_se=sqrt(c), se=se, ci95=interval(T95),
                  leave_family=[min(sens), max(sens)], by_chain=chains)
    if primary:
        result["simultaneous"] = interval(T6)
    return result


def contrast(*components):
    output = []
    for chain in trials.CHAINS:
        cols = zip(*(series[chain-1] for weight, series in components), strict=True)
        output.append([sum(value*pair[0] for value, pair in zip(col, components)) for col in cols])
    return output


def csv_text(records):
    out = StringIO()
    writer = csv.DictWriter(out, fieldnames=list(records[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(records)
    return out.getvalue()


def report(histories, receipts, dev, test):
    groups = sorted({r.family for r in test})
    primitives = {name: sc.primitive(i) for i, name in enumerate(NAMES)}
    scores = {k: sc.utility(dev, p) for k, p in primitives.items()}
    best = max(scores, key=scores.get)
    references = dict(primitives, static="static", bm25="bm25")
    table = {k: sc.by_family(test, p) for k, p in references.items()}
    matrix = [[table[k][family] for k in NAMES] for family in groups]
    records, decisions, panel = [], [], []

    def register(chain, arm, gen, kind, p):
        for r in test:
            h = r.hits(p)
            records.append(dict(chain=chain, arm=arm, gen=gen, kind=kind, review=r.key,
                                family=r.family, budget=r.budget, target=r.total,
                                pilot=r.pilot_hits, hits=h, missed=r.total-h))
        return delete_means(list(sc.by_family(test, p).values()))

    @lru_cache(None)
    def common(gate, audit, carry):
        return compare(matrix, dict(gate=gate, audit=audit, carry=carry))

    def rule_score(chain, arm, gen, rule):
        if isinstance(rule, str):
            outcome = compare(matrix, rule)
        else:
            outcome = common(rule["gate"], rule["audit"], rule["carry"])
        panel.append(dict(chain=chain, arm=arm, gen=gen, rule=rule, **outcome))
        return outcome["regret"]

    reference = {}
    for name, p in references.items():
        v = register(0, name, 0, "reference", p)
        reference[name] = dict(recall=v[0], missed=sum(r.total-r.hits(p) for r in test))
    passive = {k: rule_score(0, k, 0, k)[0] for k in ("reject", "accept")}
    vectors = {k: defaultdict(list) for k in ("active", "candidate", "regret")}
    for arm in sc.ARMS:
        for chain in trials.CHAINS:
            h = histories[chain, arm]
            for gen in range(5):
                active, rule = trials.current(h[:gen])
                item = h[gen-1] if gen else None
                if item:
                    decisions.append(dict(chain=chain, arm=arm, **item))
                # An invalid proposal is scored by retaining the unchanged parent.
                candidate = (item["proposal"] or item["parent"]) if item else sc.BASE
                key = (arm, gen)
                for kind, p in (("active", active), ("candidate", candidate)):
                    vectors[kind][key].append(register(chain, arm, gen, kind, p))
                vectors["regret"][key].append(rule_score(chain, arm, gen, rule))
    trajectories, contrasts = {}, {}
    for kind, data in vectors.items():
        trajectories[kind] = {arm: [stats(data[arm, gen]) for gen in range(5)] for arm in sc.ARMS}
        direction = -1 if kind == "regret" else 1
        targets = {"G0": data["feedback", 0], "masked": data["masked", 4]}
        if kind != "regret":
            targets.update(fixed=data["fixed", 4], reference=[delete_means(list(table[best].values()))]*6)
        final = data["feedback", 4]
        for name, other in targets.items():
            delta = contrast((direction, final), (-direction, other))
            contrasts[kind + "_vs_" + name] = stats(delta, primary=kind != "candidate")
        for arm in sc.ARMS:
            path = [data[arm, g] for g in range(5)]
            for g in range(1, 5):
                delta = contrast((direction, path[g]), (-direction, path[g-1]))
                contrasts[f"{kind}_{arm}_G{g}_increment"] = stats(delta)
            delta = contrast((direction, path[4]), (-2*direction, path[2]), (direction, path[0]))
            contrasts[f"{kind}_{arm}_late_minus_early"] = stats(delta)
    costs = []
    for name, r in sorted(receipts.items()):
        row = {k: r.get(k) for k in ("id", "requested", "effort", "actual_model", "version", "started", "finished",
                                   "seconds", "input_tokens", "cached_input_tokens", "output_tokens",
                                   "reasoning_output_tokens", "total_tokens", "cost_usd", "reconnections",
                                   "https_retry", "exit", "error")}
        row["error"] = next(x["error"] for x in decisions if x["slot"] == name)
        costs.append(row)
    summary = dict(families=groups, n=len(test), total=sum(r.total for r in test),
                   pilot=sum(r.pilot_hits for r in test), budget=sum(r.budget for r in test),
                   reference=reference, development=scores, selected=best, passive=passive,
                   trajectories=trajectories, contrasts=contrasts)
    return {"results.json": summary, "decisions.json": decisions, "panel.json": panel,
            "recall.csv": csv_text(records), "usage.csv": csv_text(costs)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    base = trials.BASE
    histories, receipts = trials.run()
    test = read_test(base)["test"]
    dev = sum(trials.load(base).values(), [])
    results = report(histories, receipts, dev, test)
    for name, value in results.items():
        path = base / name
        if not isinstance(value, str):
            value = json.dumps(value, sort_keys=True, allow_nan=False, indent=2) + "\n"
        if args.write and not path.exists():
            with path.open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(value)
        if path.read_bytes() != value.encode():
            raise ValueError("Mismatch " + name)
    print("Matched all screening analyses")
    for name, detail in results["results.json"]["contrasts"].items():
        if "simultaneous" in detail:
            print(name, detail["pp"], detail["simultaneous"])


if __name__ == "__main__":
    main()
