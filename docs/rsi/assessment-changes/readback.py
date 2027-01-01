"""Fast public checks of chronology, denominators, spending and effect estimates.

This module never opens publisher data or private client logs. Checking the
intervals from scratch also requires NumPy, through report_scores.check_public.
"""
import csv
import io
import math

import editions as e
from editions import HERE, need, document, read
import action_changes
import check_separation
import estimands
import evaluation_gate as gate
import evidence_tests
import monthly
import last_events
import resource_use
import terminal_cost


def receipts(statistics, usage):
    publication = document(HERE/"statistics.lock", statistics)
    method = document(HERE/"analysis.lock", publication["method"])
    need(method["design"] == gate.DESIGN and method["draws"] == 50000)
    for name, key in method["analysis"].items():
        path = e.ROOT/name
        need(path.resolve().is_relative_to(HERE))
        read(path, key)
    need(set(publication["files"]) == set(method["aggregates"] + method["reports"]))
    for name, key in publication["files"].items():
        need((HERE/name).name == name)
        read(HERE/name, key)

    outcome = document(gate.REVEALED, publication["outcomes"])
    sealed = gate.certified(outcome["replay"])
    observations = document(gate.INPUT, sealed["observations"])
    sample = observations["sample"]
    need(sample["target_changes_opened"] == 0 and sample["primary"] == outcome["manuscripts"] == 230)
    need(sample["primary"] == outcome["stable"] + outcome["changed"])
    need(sample["unavailable"] == 9 and sample["union_first"] == 361)
    need(sample["retained"] + sample["excluded"] == 230)
    detail = sealed["projection"]
    gate.ledger.expected(detail["counts"], sample["primary"])
    spec = document(gate.PLAN, observations["evaluation"])
    need(spec["programs"] == detail["writing"])
    resources = document(HERE/"usage.json", usage)
    need(resources["final"] == spec["final"])
    need(resources == resource_use.output(spec["final"]), "resource totals differ")
    # Constructing the specification here reads only the public programs.
    rows = gate.accepted(spec["final"])
    need(spec == gate.specification(spec["final"], rows), "unexpected evaluation inputs")
    need(resources["unique"]["status"] == detail["writing"]["status"])
    return sample, outcome["changed"], resources["unique"]


def check_numbers(left, right):
    if type(right) is dict:
        need(type(left) is dict and set(left) == set(right), "different reporting fields")
        for name in right:
            check_numbers(left[name], right[name])
    elif type(right) is float:
        need(type(left) in (int, float) and math.isclose(left, right, rel_tol=0, abs_tol=5.1e-13),
             "different numeric result")
    else:
        need(type(left) is type(right) and left == right, "different count or flag")


def check_contrasts(total, comparisons):
    terms = estimands.targets()
    need(len(terms) == len(comparisons) == 103)
    for contrast in terms:
        row = comparisons[contrast.name]
        values = [contrast.numerator(total, j) for j in range(12)]
        top = sum(values)
        bottom = 230 * 12 * 1_000_000 * contrast.divisor
        need(top == row["numerator"] and bottom == row["denominator"], contrast.name)
        need(row["positive_blocks"] == sum(x > 0 for x in values), contrast.name)
        check_numbers(row["point"], top / bottom)
        need((row["family"], row["test"]) == (contrast.family, contrast.test))
        need(row["confidence"] == (97.5 if contrast.test == "difference" else 95))


def check_scores(raw, trajectories):
    rows = list(csv.DictReader(io.StringIO(raw.decode("ascii"))))
    expected = {("shared", 1)}
    for g in range(2, 6):
        for arm in monthly.CONDITIONS:
            if arm != "swapped" or g >= 4:
                expected.add((arm, g))
    need(len(rows) == len(expected) == 15)
    for row in rows:
        arm, g = row["history"], int(row["generation"])
        need((arm, g) in expected and (row["targets"], row["blocks"]) == ("230", "12"))
        expected.remove((arm, g))
        key = ("paired" if g == 1 else arm) + f".G{g}"
        entry = trajectories[key]
        for k in terminal_cost.SCORE:
            check_numbers(float(row[k]), entry["scores"][k])
        for label in ("J", "E"):
            for name in ("keep", "install", "return", "offered_install", "offered_return", *terminal_cost.EVENTS):
                need(int(row[label + "_" + name]) == entry[label]["counts"][name], key)


def check(data, description, changed, findings, trajectories, switches, scores):
    cells = monthly.parse(data)
    sizes = monthly.validate(cells, description)
    need(sizes == findings["months"] and findings["blocks"] == 12 and findings["targets"] == 230)
    total = monthly.total(cells[str(i)] for i in range(22))
    # Persistence assigns .01 to change. The resulting loss recovers the event count.
    need(total["fixed"]["persistence"] == changed * 990**2 + (230-changed) * 10**2,
         "event count differs from persistence loss")
    rows = findings["contrasts"]
    check_contrasts(total, rows)
    check_numbers(trajectories, evidence_tests.performance(total))
    check_scores(scores, trajectories)
    ordered = {c.name:rows[c.name] for c in estimands.targets()}
    conclusion = evidence_tests.conclusion(total, ordered)
    for name, result in conclusion.items():
        check_numbers(findings[name], result)
    transitions = action_changes.Switches()
    need(set(transitions.matrices) == set(switches["changes"]))
    transitions.matrices = switches["changes"]
    transitions.installed = switches["versions"]
    transitions.seen = 230
    need(transitions.audit(total) == switches, "inconsistent transition table")
    return total


def last_memory(cost, bounds, published):
    proof = document(HERE/"signal_cost.lock", cost)
    recorded = document(HERE/"signals.lock", proof["signals"])
    need(proof["outcomes"] == published["outcomes"])
    need(recorded["replay"] == bounds["replay"] and recorded["predictions"] == bounds["predictions"])
    need(recorded["manuscripts"] == 230)
    for name, digest in recorded["scripts"].items():
        path = e.ROOT/name
        need(path.resolve().parent in (HERE, e.OLDER))
        read(path, digest)
    data = read(HERE/"signals.csv", proof["table"])
    need(last_events.verify(data, recorded["counts"]) == proof["rows"] == 528)


def audit(statistics, usage, separation, cost):
    sample, changed, bill = receipts(statistics, usage)
    results = document(HERE/"statistics.json")
    scores = document(HERE/"trajectories.json")
    need(results["verification"] == dict(draws=50000, contrasts=103, sensitivity=18, transitions=27))
    check(read(HERE/"cells.csv"), sample, changed, results, scores, document(HERE/"transitions.json"),
          read(HERE/"scores.csv"))
    bounds = document(HERE/"separation.lock", separation)
    need(bounds["replay"] == document(gate.REVEALED)["replay"])
    need(bounds["analysis"] == document(HERE/"statistics.lock", statistics)["method"])
    need(bounds["predictions"] == gate.certified(bounds["replay"])["projection"]["sha256"])
    for name, digest in bounds["scripts"].items():
        path = e.ROOT/name
        need(path.resolve().is_relative_to(HERE))
        read(path, digest)
    check_separation.compare(bounds, results)
    last_memory(cost, bounds, document(HERE/"statistics.lock", statistics))
    return changed, bill, scores, results["families"]
