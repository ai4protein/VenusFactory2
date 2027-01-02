"""Review the public revision-alert records with the standard library."""
import csv
from decimal import Decimal
from fractions import Fraction
import io
import math

from source import AREA, SUBJECTS, require
from study_runtime import editions as e
import alert_aggregate as stats
import alert_budget as expenses
import alert_contrasts as plan
import alert_evaluate as evaluation
import routing


FILES = ("trajectories.csv", "baselines.csv", "errors.csv", "transitions.csv", "comparisons.csv",
         "evidence.json")
LOCK = AREA/"statistics.lock"


def fraction(text, actual):
    value = Decimal(text)
    require(value.is_finite())
    require(abs(Fraction(value)-actual) <= Fraction(1, 10**12), "different point estimate")


def number(text):
    value = float(text)
    require(math.isfinite(value))
    return value


def imports(file, expected):
    return list(csv.DictReader(io.StringIO(e.read(file, expected).decode("ascii"), newline="")))


def verify_series(rows, baselines, totals):
    n = totals["fixed"]["n"]
    require({r["method"] for r in baselines} == set(stats.FIXED[2:]) and len(baselines) == 14)
    for row in baselines:
        require(int(row["targets"]) == n and int(row["events"]) == totals["fixed"]["events"])
        fraction(row["loss"], Fraction(totals["fixed"][row["method"]], n*10**6))
    expected = {("shared", 1), *((s, g) for s in routing.ARMS for g in range(2, 6))}
    require(len(rows) == 17)
    for row in rows:
        arm, g = row["history"], int(row["generation"])
        require((arm, g) in expected and int(row["targets"]) == n and int(row["blocks"]) == 9)
        expected.remove((arm, g))
        methods = [totals[f"alert36-{b:02}-{arm}-{g}"] for b in range(9)]
        for k, text in row.items():
            if k in ("history", "generation", "targets", "blocks", "field"):
                continue
            unit = 10**6
            if k.startswith(("action_", "different_")) or k == "responsive":
                unit = 1
            elif k == "movement":
                unit = 1000
            fraction(text, Fraction(sum(v[k] for v in methods), 9*n*unit))
    require(not expected)


def verify_errors(table, transitions, totals, shifts):
    n = totals["fixed"]["n"]*9
    require(len(table) == 170 and len(transitions) == 18)
    keys = set()
    for row in table:
        arm, g = row["history"], int(row["generation"])
        procedure, problem = row["procedure"], row["error"]
        require(procedure in ("E", "J") and problem in stats.cost.EVENTS)
        key = arm, g, procedure, problem
        require(key not in keys)
        keys.add(key)
        methods = [totals[routing.label(b, arm, g)] for b in range(9)]
        def count(x):
            return sum(v[procedure+"_"+x] for v in methods)
        change, action = problem.split("_")
        taken = action if change == "harm" else "keep"
        require(taken == row["action"] and count(taken) == int(row["actions"]))
        require(count(problem) == int(row["errors"]) and int(row["targets"])*9 == n and int(row["blocks"]) == 9)
        if problem != "wrong_keep":
            require(count("offered_"+action) == int(row["offered"]))
            require(count(("worse_" if change == "harm" else "better_")+action) == int(row["opportunities"]))
        else:
            require(row["offered"] == row["opportunities"] == "")
        fraction(row["action_rate"], Fraction(count(taken), n))
        fraction(row["per_target"], Fraction(count(problem), n))
        if count(taken):
            fraction(row["if_chosen"], Fraction(count(problem), count(taken)))
        else:
            require(row["if_chosen"] == "")
        fraction(row["excess"], Fraction(count("cost_"+problem), n*10**6))
    groups = set()
    for row in transitions:
        old = int(row["previous"])
        key = row["before"]+"_"+row["after"]
        require(old in (1, 3) and row["latest"] == "5" and row["history"] == "matched" and key in stats.SHIFTS)
        require((old, key) not in groups and int(row["trials"]) == n)
        groups.add((old, key))
        require(sum(shifts[b, old]["n_"+key] for b in range(9)) == int(row["transitions"]))
        amount = sum(shifts[b, old]["gain_"+key] for b in range(9))
        fraction(row["saving"], Fraction(amount, n*10**6))


def verify_contrasts(rows, months, totals, recorded):
    n = totals["fixed"]["n"]*9
    expected = {c.name: c for c in plan.contrasts()}
    require(len(rows) == len(expected) == 102)
    coverage = {}
    for event in stats.ERRORS:
        action = event.split("_")[-1]
        coverage["error_"+event] = {
            "coverage_"+k+"_"+action: totals[stats.case(0, "matched", 1)]["J_"+k+"_"+action] >= 20
            for k in ("better", "worse")
        }
    for row in rows:
        test = expected.pop(row["contrast"])
        require(row["family"] == test.family and row["criterion"] == test.rule)
        blocks = [test.sums(totals, b) for b in range(9)]
        point = Fraction(sum(blocks), n*test.scale)
        fraction(row["point"], point)
        lo, hi = number(row["low"]), number(row["high"])
        require(lo <= hi)
        if test.rule == "describe":
            require(row["passed"] == "")
        else:
            require(row["passed"] in ("0", "1"))
            saved = row["passed"] == "1"
            boundary = -plan.MARGIN if test.rule == "preserve" else 0.0
            if abs(lo-boundary) > 1e-12:
                require(saved == test.test(float(point), lo))
            coverage.setdefault(test.family, {})[test.name] = saved
        if "_step_" in test.name:
            require(row["decline"] in ("0", "1"))
            if abs(hi) > 1e-12:
                require(int(row["decline"]) == int(float(point) <= -plan.MARGIN and hi < 0))
        else:
            require(row["decline"] == "")
        if test.sensitivity:
            require(number(row["circular_low"]) <= number(row["circular_high"]))
            require(sum(v > 0 for v in blocks) == int(row["blocks_better"]))
            require(sum(v == 0 for v in blocks) == int(row["blocks_tied"]))
            deletions = [Fraction(sum(blocks)-z, 8*(n//9)*test.scale) for z in blocks]
            leave = []
            for table, _ in months:
                weight = table["fixed"]["n"]*9
                if weight:
                    require(weight < n)
                    removed = sum(test.sums(table, k) for k in range(9))
                    leave.append(Fraction(sum(blocks)-removed, (n-weight)*test.scale))
            for label, group in (("block", deletions), ("month", leave)):
                fraction(row["drop_"+label+"_low"], min(group))
                fraction(row["drop_"+label+"_high"], max(group))
    require(not expected and set(coverage) == set(recorded))
    for name, checks in coverage.items():
        record = recorded[name]
        failures = [key for key, ok in checks.items() if not ok]
        require(len(failures) == len(record["failed"]) and set(failures) == set(record["failed"]))
        require(len(checks) == record["required"] and sum(checks.values()) == record["passed"])
        require(record["supported"] is (not failures))


def audit(stat_pin, budget_pin):
    release = e.document(LOCK, routing.digest(stat_pin))
    usage = e.document(expenses.LOCK, routing.digest(budget_pin))
    for manifest in (release, usage):
        for path, pin in manifest["methods"].items():
            e.read(e.ROOT/path, pin)
    outcomes = e.document(evaluation.SCORED, release["outcomes"])
    binding, limits, _ = evaluation.certified(outcomes["replay"])
    require(binding["design"] == usage["design"] == release["design"] and binding["last"] == usage["last"])
    require(expenses.record(usage["design"], usage["last"], False) == budget_pin)
    resources = e.document(expenses.OUTPUT, usage["log"])
    pins = release["outputs"]
    require(pins.keys() == set(FILES))
    material = [imports(AREA/n, pins[n]) for n in FILES[:-1]]
    parsed = e.document(AREA/"evidence.json", pins["evidence.json"])
    require(parsed["resampling"]["draws"] == 50000 and parsed["checked_endpoints"] == 468)
    require(set(parsed["subjects"]) == set(SUBJECTS))
    base, records = evaluation.paths(), outcomes["statistics"]
    require(set(records) == {p.name for p in base.values()})
    for output in material:
        require(set(r["field"] for r in output) == set(SUBJECTS))
    for field in SUBJECTS:
        files = [base[field, part] for part in ("months", "changes")]
        values = stats.parse(field, *(e.read(path, records[path.name]) for path in files))
        size = {stats.month(i): t["fixed"]["n"] for i, (t, _) in enumerate(values) if t["fixed"]["n"]}
        require(size == limits[field]["months"])
        page, shifts = stats.total(values)
        require(outcomes["totals"][field] == {k: page["fixed"][k] for k in ("n", "events")})
        main, fixed, errors, changes, comparisons = [[v for v in x if v["field"] == field] for x in material]
        verify_series(main, fixed, page)
        verify_errors(errors, changes, page, shifts)
        verify_contrasts(comparisons, values, page, parsed["subjects"][field])
    first = parsed["subjects"][SUBJECTS[0]]
    require(parsed["joint"] == {k: all(v[k]["supported"] for v in parsed["subjects"].values()) for k in first})
    return resources["overall"]["usage"], outcomes["totals"], parsed
