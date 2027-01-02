"""Score complete episodes in integer millionths after independent replay."""
from __future__ import annotations

from collections import Counter, defaultdict
from itertools import product
import json
from pathlib import Path
import re

from acquire import digest, encoded, need, path
import mention_forecast as f
import review_inputs
import verify_cost as alternate

need(Path(alternate.__file__).resolve().parent == f.HERE.parent/"assessment-changes")
ROUTE = f.policies.routing
ARMS = ROUTE.ARMS
CASES = {k for i in range(1, 6) for batch in ROUTE.groups(i) for k in batch}
ACTIONS = ("keep", "install", "return")
ERRORS = ("harm_install", "miss_install", "harm_return", "miss_return")
FIXED = ("basic", "rich", "position", "pooled", "average", "fast", "slow", "local", "spelling")
COMMON = ("keep", "install", "back", "prefix")
TRACES = ("J", "M", "H")
UNIT = 1000000


def name(b, arm, g):
    return ROUTE.label(b, "shared" if g == 1 else arm, g)


def labels(hidden, row):
    need(set(row) == {"split", "x", "y"} and len(row["y"]) == 4)
    need(len(hidden) == 6 and all(re.fullmatch("[0-9a-f]{64}", x) for x in hidden))
    original = review_inputs.flags(hidden)
    need(row["y"] == original[:4])
    ending = int(hidden[-1] in set(hidden[:-1]))
    need(ending == original[4])
    return ending


def loss(value, y):
    need(type(value) is int and 10 <= value <= 990)
    need(type(y) is int and y in (0, 1))
    return (value-1000*y)**2


def decision(action, options, y):
    need(len(options) == 3 and options[0] is not None and options[1] is not None)
    need(type(action) is int and action in range(3) and options[action] is not None)
    costs = [loss(v, y) if v is not None else None for v in options]
    best = min(c for c in costs if c is not None)
    facts = {k: int(action == j) for j, k in enumerate(ACTIONS)}
    facts["regret"] = costs[action]-best
    for j, key in enumerate(("install", "return"), 1):
        has = costs[j] is not None
        saved = costs[0]-costs[j] if has else 0
        facts["offered_"+key] = int(has)
        facts["better_"+key] = int(saved >= 1000)
        facts["worse_"+key] = int(saved <= -1000)
        facts["harm_"+key] = int(action == j and saved <= -1000)
        facts["miss_"+key] = int(action == 0 and saved >= 1000)
        facts["cost_harm_"+key] = -saved*facts["harm_"+key]
        facts["cost_miss_"+key] = saved*facts["miss_"+key]
    facts["wrong_keep"] = int(action == 0 and costs[0]-best >= 1000)
    facts["cost_wrong_keep"] = facts["wrong_keep"]*facts["regret"]
    menu = [[v] if v is not None else None for v in options]
    check, actual = alternate.consequence((None, None, None, action, menu), y)
    need(check == facts and actual == costs[action])
    return facts


def correction(cold, actual, blind, y):
    c, d, k = (loss(v, y) for v in (cold, actual, blind))
    shift = actual-cold
    aligned = 2*(1000*y-cold)*shift
    need(c-d == aligned-shift**2 and k-d == (blind-actual)*(blind+actual-2000*y))
    return dict(C=c, D=d, K=k, A=c-d, T=k-d, product=aligned, square=shift**2,
                changed=int(actual != cold), movement=shift, observed_change=int(actual != blind))


def grade(row, y):
    need(set(row) == {"reference", "comparisons", "source", "index", "ticket", "check",
                      "options", "decisions"})
    need(set(row["decisions"]) == CASES)
    need(set(row["reference"]) == set(FIXED) and set(row["comparisons"]) == set(COMMON))
    need(re.fullmatch("[0-9a-f]{64}", row["check"]))
    common = row["comparisons"]
    choices = row["options"]
    cold = row["reference"]["basic"]
    keep, install, back = choices
    need(keep == common["keep"] and install == common["install"])
    need(common["back"] == (keep if back is None else back))
    need(common["prefix"] in choices)
    ref = {k: loss(v, y) for k, v in {**row["reference"], **common}.items()}
    ref["oracle"] = min(ref[k] for k in COMMON)
    ref["event"] = y
    facts = {j: decision(j, choices, y) for j in range(3) if choices[j] is not None}
    measures = {}
    for slot, packed in row["decisions"].items():
        _, arm, g = ROUTE.decode(slot)
        full = g == 1 or (arm == "matched" and g == 5)
        need(len(packed) == (7 if full else 4))
        effects = [correction(cold, first, second, y) for first, second in packed[:-3]]
        scores = dict(effects[-1])
        if full:
            for i, point in enumerate(effects, 1):
                for metric in ("A", "T"):
                    scores[metric+str(i)] = point[metric]
        actions = {}
        for mode, (choice, value) in zip(TRACES, packed[-3:], strict=True):
            need(type(choice) is int and choice in facts and choices[choice] == value)
            scores[mode] = loss(value, y)
            actions[mode] = choice
        for mode in ("M", "H"):
            scores["action_"+mode] = int(actions[mode] != actions["J"])
            scores["forecast_"+mode] = int(choices[actions[mode]] != choices[actions["J"]])
        scores.update(facts[actions["J"]])
        need(scores["J"] == ref["oracle"]+scores["regret"])
        need(g != 1 or (not scores["action_H"] and scores["H"] == scores["J"]))
        need(scores["C"] == ref["basic"])
        measures[slot] = scores
    return ref, measures


def preflight(folder, output, seal, replay):
    """This function and both projection passes have no need for the final identifier."""
    f.intake.protect(output)
    f.intake.protect(folder)
    need(seal and replay and folder != output)
    checked = f.policies.document(output, "verified.lock", replay)
    need(checked["matched"] is True)
    freeze = f.policies.document(output, "forecast.lock", checked["forecast"])
    need(freeze["eligibility"] == seal and freeze["predictions"] == checked["predictions"])
    need(freeze["method"] == {k: digest(f.content(f.HERE, k, 100000))
                             for k in ("policies.py", "mention_forecast.py")})
    need(freeze["review"]["new_requests"] == freeze["review"]["new_tokens"] == 0)
    summary = f.roles(folder, seal)
    need(freeze["counts"] == summary["targets"])
    need(sum(freeze["counts"].values()) == checked["predictions"]["rows"])
    f.confirm(checked["predictions"], path(output, "predictions.local"))
    fit, rows = f.data(folder, seal)
    need(encoded(freeze["fit"]) == encoded(f.asdict(f.policies.reference(fit))))
    return rows, summary["fingerprints"]["hidden"], freeze


def observations(folder, output, seal, replay):
    rows, key, frozen = preflight(folder, output, seal, replay)
    protected = f.intake.checked(folder, "hidden.local", key)
    answers = json.loads(protected)
    need(encoded(answers) == protected and set(answers) == set(f.CORPORA))
    readback = f.sha256()
    with path(output, "predictions.local").open("rb") as source:
        for corpus in f.CORPORA:
            need(set(rows[corpus]) == set(answers[corpus]))
            for i, ticket in enumerate(sorted(rows[corpus])):
                item = rows[corpus][ticket]
                raw = source.readline(65536)
                record = json.loads(raw)
                need(encoded(record) == raw)
                readback.update(raw)
                need((record["source"], record["index"], record["ticket"]) == (corpus, i, ticket))
                repeated = bool(item["x"][-1][1])
                need(record["reference"]["spelling"] == (990 if repeated else 10))
                y = labels(answers[corpus][ticket], item)
                ref, block = grade(record, y)
                yield corpus, i, item["split"], repeated, ref, block
        need(not source.read(1) and readback.hexdigest() == frozen["predictions"]["sha"])


def action(data):
    a, = [k for k in ACTIONS if data[k]]
    return a


def compare(start, end):
    x, z = action(start), action(end)
    gain = start["J"]-end["J"]
    need(x != z or gain == 0)
    need(gain == start["regret"]-end["regret"])
    changed = {}
    for k in ERRORS+("wrong_keep",):
        changed["resolved_"+k] = int(start[k] > end[k])
        changed["new_"+k] = int(start[k] < end[k])
        changed["savings_"+k] = start["cost_"+k]-end["cost_"+k]
    return (x, z), gain, changed


def summary(sequence):
    sizes = Counter()
    templates = {(c, ref): Counter() for c in f.CORPORA for ref in ("fixed", *sorted(CASES))}
    strata = defaultdict(Counter)
    gains, switches = defaultdict(Counter), defaultdict(Counter)
    for corpus, i, period, repeated, fixed, results in sequence:
        need(i == sizes[corpus])
        sizes[corpus] += 1
        templates[corpus, "fixed"].update(fixed)
        for k, v in results.items():
            templates[corpus, k].update(v)
        groups = ["seen" if repeated else "new"]
        if corpus == "med" and period == "test":
            groups.append("test")
        for b in range(9):
            final = results[name(b, "matched", 5)]
            for g in (1, 3):
                source = results[name(b, "matched", g)]
                (i0, i1), gain, events = compare(source, final)
                gains[corpus, g, i0, i1].update({"n": 1, "saved": gain})
                switches[corpus, g].update(events)
            for g in (1, 5):
                record = results[name(b, "matched", g)]
                for group in groups:
                    strata[corpus, g, group].update({k: record[k] for k in ("C", "D", "T", "J")})
                    strata[corpus, g, group]["n"] += 1

    output = {}
    for corpus in f.CORPORA:
        n = sizes[corpus]
        need(n > 0)
        records = {label: v for (c, label), v in templates.items() if c == corpus}
        fixed = records.pop("fixed")
        need(len(records) == 153)
        for key, data in records.items():
            need(sum(data[a] for a in ACTIONS) == n and data["C"] == fixed["basic"])
            need(data["A"] == data["C"]-data["D"] == data["product"]-data["square"])
            need(data["T"] == data["K"]-data["D"] and fixed["oracle"]+data["regret"] == data["J"])
        pairs, sample = {}, {}

        def total(g, metric):
            return sum(records[name(b, "matched", g)][metric] for b in range(9))

        for g in (1, 3):
            table = {i+"_"+j: dict(n=gains[corpus, g, i, j]["n"], saved=gains[corpus, g, i, j]["saved"])
                     for i, j in product(ACTIONS, repeat=2)}
            need(sum(r["n"] for r in table.values()) == n*9)
            need(sum(r["saved"] for r in table.values()) == total(g, "J")-total(5, "J"))
            changes = switches[corpus, g]
            for k in ERRORS+("wrong_keep",):
                need(changes["resolved_"+k]-changes["new_"+k] == total(g, k)-total(5, k))
                need(changes["savings_"+k] == total(g, "cost_"+k)-total(5, "cost_"+k))
            pairs[str(g)] = dict(table=table, changes=changes)
        for g in (1, 5):
            groups = ("new", "seen", "test") if corpus == "med" else ("new", "seen")
            table = {k: strata[corpus, g, k] or None for k in groups}
            need(sum((table[k] or {}).get("n", 0) for k in ("new", "seen")) == 9*n)
            need(all(not entry or entry["n"] % 9 == 0 for entry in table.values()))
            for metric in ("C", "D", "T", "J"):
                need(sum((table[k] or {}).get(metric, 0) for k in ("new", "seen")) == total(g, metric))
            sample[str(g)] = table
        output[corpus] = dict(n=n, fixed=fixed, rules=records, comparisons=pairs, strata=sample)
    return output
