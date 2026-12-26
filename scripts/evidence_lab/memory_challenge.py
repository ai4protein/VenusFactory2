"""Reassess the same historical rule replacements at every memory checkpoint.

This secondary score uses only the graded evaluation. It cannot collect a model
response or generate a transfer table. Run after sealing the primary results.
"""
from __future__ import annotations

import argparse
from collections import Counter
from itertools import permutations
from pathlib import Path

from . import evaluate_memory, run_memory as run

dm = run.dm
gate = dm.gate
HISTORY = {
    "decisions.json": "610c0b48ed881fadb7842345c08bf42c8c561e89b3cf4f89e146c1b317dd1b50",
    "dispatch.json": "e8fb448ba5dae220c85a9d4838efaa14aa092c05da7e1d1dd3a4680e048ce059",
    "locked.json": "312faf1fd165d777310d358b9c507af5353136aa75898024b05a8d1cd7339a42",
}
ERRORS = ("false_accept", "false_reject", "false_rollback")


def _key(rule):
    return rule["gate"], rule["carry"], tuple(rule["cuts"])


def history(folder):
    for name, expected in HISTORY.items():
        run.check(run.inputs(folder/name) == expected, "Changed historical input "+name)
    rows = run.read(folder/"decisions.json")["histories"]
    return transitions(rows)


def transitions(rows):
    """Use the proposed replacement even when it was declined. Preserve duplicates."""
    ordered = []
    for g in (2, 3, 4):
        for c in run.CHAINS:
            entry = rows[f"{c}-truth"][g-1]
            name = f"g{g}-c{c}-truth"
            run.check(entry["slot"] == name, "Historical slot order")
            rule = entry["proposal"]
            run.check((rule is None) == bool(entry["error"]), "Inconsistent historical failure")
            ordered.append(dict(slot=name, before=entry["before"], proposal=rule,
                                action=entry["action"], error=entry["error"]))
    return ordered


def describe(changes):
    valid = [(r["slot"], _key(r["before"]), _key(r["proposal"])) for r in changes if not r["error"]]
    proposals = len({q for _, p, q in valid})
    pairs = {}
    for name, p, q in valid:
        pairs.setdefault((p, q), []).append(name)
    return dict(slots=[r["slot"] for r in changes], valid=len(valid), failed=len(changes)-len(valid),
                failed_slots={r["slot"]: r["error"] for r in changes if r["error"]},
                actions=dict(Counter(r["action"] for r in changes)),
                distinct_proposals=proposals, repeated_proposals=len(valid)-proposals,
                distinct_changes=len(pairs), repeated_changes=len(valid)-len(pairs),
                repeated_slots=[slots for slots in pairs.values() if len(slots) > 1])


def triple_gains(changes, common):
    """One integer basis-point difference per triple and historical slot."""
    run.check(len(common) == 6 and all(len(row) == 15 for row in common), "Unbalanced ranking panel")
    utilities = {}

    def value(rule):
        key = _key(rule)
        if key not in utilities:
            utilities[key] = dm.utility(rule, common)
        return utilities[key]

    # dm.utility is negative mean regret and retains exact fractions.
    return [0 if r["error"] else round(value(r["proposal"])-value(r["before"])) for r in changes]


def nested(gains):
    """Take adjacent disjoint threes. Reuse all role assignments only within each group."""
    run.check(len(gains) == 50 and all(len(row) == 18 for row in gains), "Unexpected challenge shape")
    run.check(all(type(x) == int and abs(x) <= 10000 for row in gains for x in row), "Bad rule gain")
    return [[case for oriented in permutations(gains[i:i+3]) for case in zip(*oriented, strict=True)]
            for i in range(0, 48, 3)]


def signs(values):
    return dict(beneficial=sum(v > 0 for v in values), harmful=sum(v < 0 for v in values),
                tied=values.count(0))


def coverage(gains, groups):
    # Each triple's outcome appears twice among the six orientations.
    status = [set((z > 0)-(z < 0) for _, _, z in group) for group in groups]
    positive = sum(1 in s for s in status)
    negative = sum(-1 in s for s in status)
    return dict(positive_groups=positive, negative_groups=negative, both_groups=sum({-1, 1} <= s for s in status),
                all_tie_groups=sum(s == {0} for s in status), groups=len(groups),
                used_triple_slots=signs([x for r in gains[:48] for x in r]),
                by_slot=[signs(list(col)) for col in zip(*gains[:48], strict=True)])


def _action(rule, x, y):
    if rule == "keep":
        return "reject"
    if rule == "update":
        return "accept"
    if rule == "mean":
        return "accept" if x+y > 0 else "rollback"
    return gate.act(rule, x, y)


def assess(rules, groups):
    """Aggregate all chains before deleting a group. Every group has equal size."""
    run.check(rules and len(groups) > 1 and groups[0] and all(len(b) == len(groups[0]) for b in groups),
              "Unequal or empty groups")
    errors, cost, actions = Counter(), Counter(), Counter()
    losses = []
    for group in groups:
        total = 0
        for rule in rules:
            for x, y, z in group:
                action = _action(rule, x, y)
                actions[action] += 1
                regret = max(0, -z if action == "accept" else z)
                total += regret
                if regret:
                    errors["false_"+action] += 1
                    cost["false_"+action] += regret
        losses.append(total)
    count = len(groups)*len(groups[0])*len(rules)
    run.check(sum(actions.values()) == count and sum(losses) == sum(cost.values()), "Invalid accounting")
    summary = dict(opportunities=count, regret_pp=sum(losses)/(100*count),
                   actions={a: actions[a] for a in gate.ACTIONS},
                   errors={name: errors[name] for name in ERRORS},
                   costs_pp={name: cost[name]/(100*count) for name in ERRORS})
    return summary, losses


def contrast(record, reference, denominator):
    """Positive reductions favour record. Arrays contain total bp per group."""
    n = len(record)
    run.check(n >= 2 and len(reference) == n and denominator > 0, "Unpaired comparison")
    differences = [other-current for current, other in zip(record, reference, strict=True)]
    total = sum(differences)
    scale = 100*denominator
    omitted = [(total-d)/(scale*(n-1)) for d in differences]
    return dict(pp=total/(scale*n), leave_group=[min(omitted), max(omitted)],
                by_group_pp=[d/scale for d in differences])


def judge(paths, gains):
    groups = nested(gains)
    arms, risks, controls = {}, {}, {}
    for arm in dm.ALL:
        checkpoints = []
        for g in range(6):
            rules = [dm.START if g == 0 else paths[c, arm][g-1]["after"]["rule"] for c in run.CHAINS]
            summary, risks[arm, g] = assess(rules, groups)
            checkpoints.append(dict(summary, distinct_rules=len(set(map(_key, rules)))))
        arms[arm] = checkpoints
    for key in ("keep", "update", "mean"):
        controls[key] = assess([key], groups)[0]
    run.check(controls["mean"]["regret_pp"] == arms["record"][0]["regret_pp"], "G0 mismatch")
    refs = {a: risks[a, 5] for a in dm.ALL if a != "record"}
    refs["G1"] = risks["record", 1]
    differences = {key: contrast(risks["record", 5], ref, len(groups[0])*len(run.CHAINS))
                   for key, ref in refs.items()}
    return dict(arms=arms, controls=controls, contrasts=differences, support=coverage(gains, groups))


def analyse(changes, paths, design, rows, expected):
    data = run.panel.Panel(rows, source="expert", strict=False)
    groups, remainder = run.panel.chunks(data.families, "external")
    run.check(groups == expected["triples"] and remainder == expected["omitted"], "Changed assignment")
    run.check(len(groups) == 50 and len(remainder) == 1, "Unexpected family coverage")
    gains = [triple_gains(changes, data.common(g, design["anchor"], design["menu"])) for g in groups]
    return dict(historical=describe(changes), triple_gain_bp=gains,
                used_triples=[list(range(i, i+3)) for i in range(0, 48, 3)], omitted_triples=[48, 49],
                **judge(paths, gains))


def evaluate_sealed(base=run.BASE, *, write=False):
    for name in ("locked.json", "decisions.json", "transfer.json", "results.json"):
        run.check((base/name).is_file() and not (base/name).is_symlink(), "Missing sealed input "+name)
    changes = history(base.parent/"attribution-study")
    paths, design = run.collect(base)
    data, primary = run.read(base/"transfer.json"), run.read(base/"results.json")
    run.check(data["meta"] == run.read(base/"inventory.json"), "Transfer inventory changed")
    run.check(primary["transfer"] == run.inputs(base/"transfer.json"), "Unverified transfer")
    graded = evaluate_memory.evaluate(paths, design, data["rows"], strict=False)
    run.check(primary["graded"] == graded, "Different graded panel or estimates")
    report = analyse(changes, paths, design, data["rows"], graded)
    files = ["locked.json", "decisions.json", "transfer.json", "results.json", "challenge.md"]
    report["sources"] = dict(historical=HISTORY, current={k: run.inputs(base/k) for k in files},
                             implementation=run.inputs(Path(__file__)))
    run.verify(base/"challenge.json", report, create=write)
    print("Verified 18 historical rule changes across 16 groups")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    evaluate_sealed(write=parser.parse_args().write)
