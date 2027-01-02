"""Verify observation budgets and point estimates with exact fractions."""
from fractions import Fraction

import prefix_forecasts as prediction
import prefix_totals as monthly
from prefix_forecasts import HERE, AREA, e, routing, main, totals
from source import SUBJECTS, read, require
from alert_readback import imports, fraction, number


BUDGETS = ("0", "1", "2", "3", "4", "mean")
CONTROLS = dict(G1=("shared", 1), G3=("matched", 3),
                ordinary=("ordinary", 5), withheld=("withheld", 5), displaced=("displaced", 5))


def averages(months, prefix, n):
    data = {}
    for generation in routing.ROUNDS:
        for group in routing.arms(generation):
            names = [routing.label(b, group, generation) for b in range(9)]
            cell = {}
            for m in ("D", "K"):
                base = sum(t[name]["C"] for t, _ in months for name in names)
                observed = sum(t[name][m] for t, _ in months for name in names)
                intermediate = [sum(t[name][m+k] for t in prefix for name in names) for k in ("1", "2", "3")]
                cell[m] = [Fraction(v, n*9*10**6) for v in (base, *intermediate, observed)]
                cell[m].append(sum(cell[m][1:])/4)
            for j, key in enumerate(BUDGETS):
                d, blind = cell["D"][j], cell["K"][j]
                data[group, generation, key] = dict(D=d, K=blind, A=cell["D"][0]-d, T=blind-d)
    require(len(data) == 102)
    return data


def check_points(records, changes, values, same, n):
    require(len(records) == len(values))
    seen = set()
    for r in records:
        key = r["history"], int(r["generation"]), r["observations"]
        require(key in values and key not in seen and int(r["targets"]) == n and int(r["blocks"]) == 9)
        seen.add(key)
        for m, v in values[key].items():
            fraction(r[m], v)
    expected = {(m, k, label) for m in ("A", "T", "D") for k in BUDGETS[1:] for label in CONTROLS}
    for row in changes:
        m, k, label = row["metric"], row["observations"], row["reference"]
        require((m, k, label) in expected)
        expected.remove((m, k, label))
        earlier, stage = CONTROLS[label]
        delta = values["matched", 5, k][m]-values[earlier, stage, k][m]
        fraction(row["point"], -delta if m == "D" else delta)
        require(number(row["low"]) <= number(row["high"]))
        if k == "4":
            reference = same[f"{m}_G5_{label}"]
            require(all(row[f] == reference[f] for f in ("point", "low", "high")))
    require(not expected)


def audit(curves_pin, statistics_pin):
    result = read(HERE/"curves.lock", routing.digest(curves_pin))
    require(statistics_pin == result["statistics"])
    summary = read(AREA/"statistics.lock", statistics_pin)
    answers = read(main.SCORED, summary["outcomes"])
    counts = read(prediction.COUNTS, result["counts"])
    require(counts["outcomes"] == summary["outcomes"])
    lock = read(prediction.SEALED, counts["prefix"])
    require(lock["methods"] == prediction.methods() and lock["replay"] == answers["replay"])
    routing.digest(lock["digest"])
    require(lock["targets"] == {f: answers["totals"][f]["n"] for f in SUBJECTS})
    require(lock["histories"] == 153*sum(lock["targets"].values()))
    require(lock["patterns"] == lock["histories"]*31)
    require(result["resampling"] == dict(draws=50_000, omitted=read(
        AREA/"evidence.json", summary["outputs"]["evidence.json"])["resampling"]["omitted"], primary_pairs=30))
    require(set(counts["files"]) == {monthly.location(f).name for f in SUBJECTS})
    tables = ("budgets.csv", "differences.csv")
    require(set(result["files"]) == set(tables))
    points, pairs = (imports(HERE/f, result["files"][f]) for f in tables)
    require(len(points) == 204 and len(pairs) == 150)
    other = imports(AREA/"comparisons.csv", summary["outputs"]["comparisons.csv"])
    for subject in SUBJECTS:
        first = [main.paths()[subject, k] for k in ("months", "changes")]
        primary = totals.parse(subject, *(e.read(p, answers["statistics"][p.name]) for p in first))
        file = monthly.location(subject)
        prefix = monthly.parse(subject, e.read(file, counts["files"][file.name]), primary)
        n = sum(t["fixed"]["n"] for t, _ in primary)
        require(n == lock["targets"][subject])
        values = averages(primary, prefix, n)
        same = {v["contrast"]: v for v in other if v["field"] == subject}
        check_points([r for r in points if r["field"] == subject],
                     [r for r in pairs if r["field"] == subject], values, same, n)
    return result["counts"], dict(budgets=len(points), paired=len(pairs), **result["resampling"])
