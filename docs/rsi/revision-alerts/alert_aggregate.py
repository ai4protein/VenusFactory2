"""Summarize predictions by field, filing month and writing history.

The course of a decision remains local. Public records are integer sums,
with one independent reference row for each subject and month.
"""
from collections import Counter
import csv
import io

from source import SUBJECTS, require
from study_runtime import editions as e
import routing
import terminal_cost as cost
import verify_cost as peer


PERIODS = tuple(range(30))
FIXED = ("n", "events", *cost.FIXED, *cost.COMMON)
CHANGES = ("C_D", "K_D", "J_M", "J_H", "E_F", "E_P", "E_N", "E_U")
ACTIONS = ("J_M", "J_H", "E_F", "E_P", "E_N", "E_U")
EXTRA = ("K", "T", "movement", "product", "square", "responsive",
         *("different_"+v for v in CHANGES), *("action_"+v for v in ACTIONS))
VARIABLE = ("n", *cost.SCORE, *cost.REVIEW, *EXTRA)
HEADER = ("field", "month", "history", *FIXED, *VARIABLE[1:])
CASES = tuple(sorted(k for g in routing.ROUNDS for row in routing.groups(g) for k in row))
LABELS = ("fixed", *CASES)
ERRORS = ("harm_install", "miss_install", "harm_return", "miss_return")
SHIFTS = tuple(f"{a}_{b}" for a in cost.ACTIONS for b in cost.ACTIONS)
PAIRS = (*("n_"+k for k in SHIFTS), *("gain_"+k for k in SHIFTS),
         *("resolved_"+k for k in ERRORS), *("introduced_"+k for k in ERRORS))
SWITCHES = ("field", "month", "block", "old", *PAIRS)


def month(t):
    require(type(t) is int and t in PERIODS)
    return f"{2022+(t+6)//12:04}-{(t+6)%12+1:02}"


def case(b, arm, g):
    require(arm in routing.ARMS)
    return routing.label(b, "shared" if g == 1 else arm, g)


def measures(name):
    return FIXED if name == "fixed" else VARIABLE


def empty():
    return {name: dict.fromkeys(measures(name), 0) for name in LABELS}


def comparisons():
    return {(b, z): dict.fromkeys(PAIRS, 0) for b in range(9) for z in (1, 3)}


def changes(record, y):
    probs = record["forecasts"]
    paths = record["traces"]
    c, a, k = (probs[n] for n in ("C", "D", "K"))
    movement = a-c
    data = dict(K=cost.loss(k, y), T=cost.loss(k, y)-cost.loss(a, y), movement=movement,
                product=2*movement*(1000*y-c), square=movement**2,
                responsive=int(len(set(record["patterns"])) > 1))
    require(data["K"] == ((1000-k) if y else k)**2)
    require(data["T"] == (k-a)*(k+a-2000*y))
    require(data["product"]-data["square"] == cost.loss(c, y)-cost.loss(a, y))
    for pair in CHANGES:
        x, z = pair.split("_")
        data["different_"+pair] = int(probs[x] != probs[z])
        if pair in ACTIONS:
            data["action_"+pair] = int(paths[x][3][3] != paths[z][3][3])
    return data


def grade(row, y):
    require(e.integer(y, 0, 1) and set(row["programs"]) == set(CASES))
    simple = {}
    for k, v in row["programs"].items():
        require(set(v) == {"forecasts", "patterns", "traces"})
        simple[k] = dict(forecasts={x: z for x, z in v["forecasts"].items() if x != "K"}, traces=v["traces"])
    view = dict(row, programs=simple)
    result = cost.frame(view, y)
    peer.confirm(view, y, result)
    result["fixed"]["events"] = y
    for name in CASES:
        result[name].update(changes(row["programs"][name], y))
    return result


def record_transitions(table, result):
    for (block, old), entry in table.items():
        first = result[case(block, "matched", old)]
        last = result[case(block, "matched", 5)]
        a, = [k for k in cost.ACTIONS if first["J_"+k]]
        b, = [k for k in cost.ACTIONS if last["J_"+k]]
        gain = first["J"]-last["J"]
        require(a != b or gain == 0)
        entry["n_"+a+"_"+b] += 1
        entry["gain_"+a+"_"+b] += gain
        for event in ERRORS:
            key = "J_"+event
            entry["resolved_"+event] += int(first[key] > last[key])
            entry["introduced_"+event] += int(last[key] > first[key])


def add(main, portion):
    require(main.keys() == portion.keys())
    for name, fields in portion.items():
        row = main[name]
        require(row.keys() == fields.keys())
        for key, value in fields.items():
            row[key] += value


def validate(totals, shifts):
    require(totals.keys() == set(LABELS) and shifts.keys() == comparisons().keys())
    peer.totals(totals)
    n = totals["fixed"]["n"]
    require(0 <= totals["fixed"]["events"] <= n)
    for name, row in totals.items():
        require(row.keys() == set(measures(name)))
        if name == "fixed":
            require(all(100*n <= row[k] <= 980100*n for k in FIXED[2:]))
            continue
        require(row["T"] == row["K"]-row["D"] and row["A"] == row["product"]-row["square"])
        require(-980*n <= row["movement"] <= 980*n and 0 <= row["square"] <= 960400*n)
        require(row["movement"]**2 <= n*row["square"])
        require(all(100*n <= row[k] <= 980100*n for k in (*cost.SCORE, "K") if k != "A"))
        require(all(0 <= row[k] <= n for k in EXTRA[5:]))
        require(row["responsive"] >= row["different_K_D"])
    for (b, old), info in shifts.items():
        one = totals[case(b, "matched", old)]
        five = totals[case(b, "matched", 5)]
        require(info.keys() == set(PAIRS) and all(type(u) is int for u in info.values()))
        require(sum(info["n_"+k] for k in SHIFTS) == n)
        require(sum(info["gain_"+k] for k in SHIFTS) == one["J"]-five["J"])
        for action in cost.ACTIONS:
            require(sum(info[f"n_{action}_{k}"] for k in cost.ACTIONS) == one["J_"+action])
            require(sum(info[f"n_{k}_{action}"] for k in cost.ACTIONS) == five["J_"+action])
            require(info[f"gain_{action}_{action}"] == 0)
        for key in SHIFTS:
            require(0 <= info["n_"+key] <= n and abs(info["gain_"+key]) <= 980000*info["n_"+key])
        for key in ERRORS:
            a, b0 = info["resolved_"+key], info["introduced_"+key]
            require(0 <= a <= one["J_"+key] and 0 <= b0 <= five["J_"+key])
            require(a-b0 == one["J_"+key]-five["J_"+key] and a+b0 <= n)


def total(series):
    overall, changeset = empty(), comparisons()
    for table, moves in series:
        add(overall, table)
        add(changeset, moves)
    validate(overall, changeset)
    return overall, changeset


def accumulate(rows, outcomes, calendar):
    groups = {s: [(empty(), comparisons()) for _ in PERIODS] for s in SUBJECTS}
    counts = Counter()
    for (record, _), y, (field, index, t) in zip(rows, outcomes, calendar, strict=True):
        require(field in SUBJECTS and counts[field] == index and t in PERIODS)
        require((record["subject"], record["index"], record["period"]) == (field, index, t))
        counts[field] += 1
        values = grade(record, y)
        table, pairs = groups[field][t]
        add(table, values)
        record_transitions(pairs, values)
    for name, matrices in groups.items():
        for stats, events in matrices:
            validate(stats, events)
            require(stats["fixed"]["n"] <= 16)
        require(total(matrices)[0]["fixed"]["n"] == counts[name])
    return groups


def export(field, series):
    require(field in SUBJECTS and len(series) == len(PERIODS))
    a = io.StringIO(newline="")
    b = io.StringIO(newline="")
    main = csv.DictWriter(a, fieldnames=HEADER, lineterminator="\n")
    other = csv.DictWriter(b, fieldnames=SWITCHES, lineterminator="\n")
    main.writeheader()
    other.writeheader()
    for t, (table, transitions) in enumerate(series):
        validate(table, transitions)
        for name in LABELS:
            main.writerow(dict(field=field, month=month(t), history=name, **table[name]))
        for i, j in sorted(transitions):
            other.writerow(dict(field=field, month=month(t), block=i, old=j, **transitions[i, j]))
    return a.getvalue().encode("ascii"), b.getvalue().encode("ascii")


def parse(field, scores, shifts):
    groups = [(empty(), comparisons()) for _ in PERIODS]
    rows = csv.DictReader(io.StringIO(scores.decode("ascii"), newline=""))
    moves = csv.DictReader(io.StringIO(shifts.decode("ascii"), newline=""))
    require(tuple(rows.fieldnames) == HEADER and tuple(moves.fieldnames) == SWITCHES)
    for t, (table, transitions) in enumerate(groups):
        for name in LABELS:
            row = next(rows)
            require((row["field"], row["month"], row["history"]) == (field, month(t), name))
            table[name] = {k: int(row[k]) for k in measures(name)}
        for b, early in sorted(transitions):
            row = next(moves)
            require((row["field"], row["month"], int(row["block"]), int(row["old"])) ==
                    (field, month(t), b, early))
            transitions[b, early] = {k: int(row[k]) for k in PAIRS}
        validate(table, transitions)
    require(next(rows, None) is None and next(moves, None) is None)
    require(export(field, groups) == (scores, shifts))
    return groups
