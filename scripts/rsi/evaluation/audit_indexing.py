"""Recheck the released indexing studies without articles, credentials or a model."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HOME = Path(__file__).resolve().parents[3] / "docs" / "rsi"
SERIES = ("curation-adaptation", "common-edit", "return-evidence")
PUBLIC = {
    "curation-adaptation": {
        "authoring.lock": "e3d1ee12674c8eb8a3377787fc4c961ce574a078508ddf4bdb889e8282d25a08",
        "delivery.lock": "cdd305cf3e89dadcc6d680870927e2255b9de17f3c7064b84afea9d3055e079f",
        "results.lock": "5606188275a837d3785a9c94ac820a865a6485090f2ae17d6dd965f38ba4d8d4",
    },
    "common-edit": {
        "training.json": "d678bcef825e3d4ac0f1d38a3e2c3cf365eb5908b060657c4eb4fe5eb408feee",
        "return_counts.json": "787ead979b1cf2a20f5108fe959fbc9665d4d74bd94741357af8786a1ff85564",
    },
    "return-evidence": {
        "imports.lock": "e9c9eff568f91d5ac461bfa923f996114f67c11f8f9db2a206276962360f2f33",
        "training.json": "77d1c7ef74f1c64a612691936d2ad9a56e25826cb71708ff0018e40780cc816b",
        "comparisons.json": "09cb24ea9d77662d30b5383ba36311879455a3e0bb1b51d3d9402eddb2f6c221",
        "closed_one.lock": "21269aad257089520a178a2442b293fee0210f4b37fcfaf9179ea8f990a8efc6",
        "closed_two.lock": "27bde584fbf6d037ce248646a0d9b700bfe696590cfdfe53a0a3bccdacf3d3fc",
        "results.lock": "3babbb63288f962ee0fcdbf763c92765e7324d002d7e58f2b1a1ae2cb39d50c5",
        "histories.json": "54bdbf8042497f64d8721ec092b710fcb1ee347bb116d2cabb260fd602d0416c",
        "exchanges.lock": "9e499ee18798fb563aac76c2c2cb90a9edf66c4fe9dad6b0e642ab6a23439f41",
        "signal.lock": "1018b653f143f2e746d3600e7f86282126c52b67399667b238792f3c90966743",
        "information_results.lock": "bba657bed37d2068d0adff2b2a27cb5ed76416407e10731e5d46e865dc28169b",
    },
}


def require(ok, why):
    if not ok:
        raise ValueError(why)


def checked(folder, name, digest):
    require(isinstance(name, str) and name == Path(name).name and name not in ("", ".", ".."),
            "A published record must be a single filename")
    path = folder / name
    require(path.resolve() == path and path.parent == folder and path.is_file(), f"Missing file {name}")
    data = path.read_bytes()
    require(hashlib.sha256(data).hexdigest() == digest, f"Changed {name}. Check the revision and LF endings.")
    return data


def packet(directory):
    return {name: json.loads(checked(directory, name, key)) for name, key in PUBLIC[directory.name].items()}


def run(directory, script, *args, numpy=False, capture=False):
    command = [sys.executable, "-B", "-W", "error"]
    if not numpy:
        command.append("-S")
    child = subprocess.run([*command, script, *args], cwd=directory, stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE if capture else None, check=True)
    if capture:
        return json.loads(child.stdout)


def charges(body):
    table = body["aggregate"]
    total = table["measured"]
    statuses = table["response_status"]
    require(set(statuses) <= {"valid", "failed_delivery", "invalid_expression"}, "Unknown response status")
    require(type(table["n"]) is int and table["n"] > 0, "Empty round")
    require(statuses and all(type(n) is int and n >= 0 for n in statuses.values()) and
            table["n"] == sum(statuses.values()), "Incorrect opportunity count")
    for k in ("input_tokens", "output_tokens", "total_tokens", "cached_input_tokens", "reasoning_output_tokens"):
        require(table["missing"][k] == 0 and type(total[k]) is int and total[k] >= 0, "Incomplete token counts")
    require(total["total_tokens"] == total["input_tokens"] + total["output_tokens"], "Double counting")
    require(0 <= total["cached_input_tokens"] <= total["input_tokens"], "Wrong cache accounting")
    require(0 <= total["reasoning_output_tokens"] <= total["output_tokens"], "Wrong reasoning accounting")
    return table["n"], table["response_status"].get("valid", 0), total["total_tokens"]


def decision_review(directory, resample):
    roots = packet(directory)
    pins = PUBLIC[directory.name]
    run(directory, "verify_usage.py", pins["authoring.lock"])
    run(directory, "verify_clients.py", pins["authoring.lock"], pins["delivery.lock"])
    run(directory, "analysis_tables.py", "--check", pins["results.lock"])
    run(directory, "verify_steps.py", pins["results.lock"])
    run(directory, "delayed_checks.py", "--check", pins["results.lock"])
    if resample:
        run(directory, "verify_inference.py", pins["results.lock"], numpy=True)
    info = json.loads(checked(directory, "usage.json", roots["authoring.lock"]["records"]["usage.json"]))
    seal = roots["results.lock"]["public"]
    outcomes = json.loads(checked(directory, "outcomes.json", seal["outcomes.json"]))
    require(set(outcomes["assessments"]) == {"same", "other"}, "Expected both samples")
    for label, data in outcomes["assessments"].items():
        require(len(data["rows"]) == 32, "Wrong comparison count")
        sample = {"same": "ProGene and DrugProt", "other": "GENIA"}[label]
        print(sample, sum(r["qualifies"] for r in data["rows"]), "of", len(data["rows"]), "contrasts passed")
    print("Joint conclusions", outcomes["judgments"])
    total = charges(info)
    require(total[0] == 156, "Incomplete authoring round")
    return total


def teaching(directory, roots):
    report = roots["training.json"]
    if report["controls"]["failures"]:
        require(not report["eligible"] and report["unmet"], "Control screen failed")
    else:
        rows = report["teaching"]["opportunities"]
        require(set(rows) == {"better_install", "worse_install", "better_return", "worse_return",
                              "missed", "harmful_install", "harmful_return"}, "Missing decision class")
        require(all(type(journals) is int and type(pairs) is int and 0 <= journals <= pairs and
                    (pairs == 0) == (journals == 0) for pairs, journals in rows.values()),
                "Impossible event counts")
        failures = [k for k, (pairs, journals) in rows.items() if pairs < 6 or journals < 3]
        require(len(failures) == len(report["unmet"]) and set(failures) == set(report["unmet"]),
                "Incorrect opportunity screen")
    require(report["eligible"] == (not report["unmet"]), "Incorrect intake conclusion")
    if report["teaching"] is not None:
        n, j = report["teaching"]["opportunities"]["harmful_return"]
        print(directory.name, "pairs with a harmful return", n, "journal groups", j)
    if not report["eligible"]:
        require(not any((directory / n).exists() for n in
                        ("comparisons.json", "editing.lock", "messages_one.lock", "charged_one.json",
                         "assignments.json", "measurement.lock", "support.lock", "target.lock", "results.lock")),
                "Unexpected continuation after a failed screen")
        print(directory.name, "stopped before editing", report["unmet"])
    return report["eligible"]


def first_screen(directory):
    roots = packet(directory)
    table = roots["return_counts.json"]
    counts = table["counts"]
    for axis in ("orders", "rounds"):
        require(len(table[axis]) == {"orders": 12, "rounds": 5}[axis], "Missing orders or turns")
        require(all(sum(part.get(k, 0) for part in table[axis]) == v for k, v in counts.items()),
                f"Wrong count by {axis}")
    require(counts["turn"] == 1440 and counts["chosen"] + counts["declined"] == counts["eligible"],
            "Inconsistent teaching records")
    require(counts["eligible"] + counts["no_return"] == counts["turn"] and
            sum(counts[name] for name in ("gain", "tie", "loss")) == counts["eligible"] and
            sum(counts["chosen_" + name] for name in ("gain", "tie", "loss")) == counts["chosen"],
            "Inconsistent return opportunities")
    for name, (events, pairs, journals) in table["units"].items():
        require(events == counts.get(name, 0) and 0 <= journals <= 16 and 0 <= pairs <= 24 and
                journals <= pairs <= events and (events == 0) == (journals == 0),
                "Inconsistent number of distinct events")
    require(table["training"] == PUBLIC[directory.name]["training.json"], "Changed screen")
    require(not teaching(directory, roots) and table["calls"] == 0, "Incorrect failure handling")
    confirm = table["units"]["chosen_loss"]
    require(confirm[1:] == roots["training.json"]["teaching"]["opportunities"]["harmful_return"],
            "Inconsistent harmful return counts")
    print("Losses", confirm[0], "distinct article pairs", confirm[1], "distinct journal groups", confirm[2])


def check_limits(rows, limits):
    """Check the attainable effects recorded before the target votes were graded."""
    linear = {q["name"]: q for q in rows if q["group"] != "errors"}
    require(set(linear) == set(limits) and len(linear) == 51, "Missing limit")
    for name, bound in limits.items():
        item = linear[name]
        width = bound["high"]
        reduced = bound["reduced_high"]
        require(bound["low"] == -width and abs(item["estimate"]) <= width and
                abs(item["no_shared_author"]) <= reduced, "Estimate outside prescoring limits")
        possible = width > 0 and width >= item["lower_limit"]
        require(possible == bound["meets_minimum"], "Disagreement on attainable gain")
        if not possible:
            require(not item["checks"]["effect"], "Unattainable gain")
        if not reduced:
            require(not item["checks"]["authors"], "Zero scope after author exclusion")


def linked(directory, name, digest):
    return json.loads(checked(directory, name, digest))


def intake(directory, roots):
    """Follow the released digests back to sampling and recheck the annual flow of records."""
    training = roots["training.json"]
    labels = linked(directory, "demonstrations.lock", training["seal"])
    require(labels["status"] == "independently_reproduced", "Unverified teaching projection")
    teaching_plan = linked(directory, "teaching.lock", labels["plan"])
    features = linked(directory, "positions.json", teaching_plan["positions"])
    position_plan = linked(directory, "positions.lock", features["lock"])
    audit = linked(directory, "allocation.lock", position_plan["audit"])
    selected = linked(directory, "sampling.json", position_plan["sample"])
    plan = linked(directory, "sampling_keywords.lock", selected["plan"])
    for name, key in roots["imports.lock"]["sources"].items():
        checked(directory, name, key)
    require(roots["imports.lock"]["sampling"] == selected["plan"], "Different intake reader")
    received = linked(directory, "received.json", plan["complete"])
    request = linked(directory, "metadata.lock", received["plan"])
    calendar = linked(directory, "enumeration.json", request["enumeration"])
    require(len(calendar["months"]) == 120 and len(calendar["coverage"]) == 240, "Calendar coverage")
    require(sum(row["available"] for row in calendar["months"].values()) == calendar["available"],
            "Inconsistent monthly coverage")
    flow = selected["flow"]
    require(received["eligible"] and received["requested"] == calendar["kept"] and
            received["located"] == flow["total"]["input"] == received["requested"] - received["missing"],
            "Metadata count mismatch")
    require(len(received["batches"]) == len(request["batches"]) and
            sum(row[1] for row in received["batches"]) == received["located"], "Missing response")
    require(set(flow["years"]) == set(map(str, range(2016, 2026))), "Years do not match the plan")
    for year, row in flow["years"].items():
        require(row["input"] == sum(row["first"].values()) == received["received"][year], "Wrong annual total")
    for field in ("first", "any_match"):
        for k, n in flow["total"][field].items():
            require(sum(r[field][k] for r in flow["years"].values()) == n, "Wrong exclusion count")
    sample = selected["sample"]
    require(sample["capacity"] and not sample["unmet"] and not audit["unmatched"], "Insufficient sample")
    require(audit["sample"] == position_plan["sample"], "Different allocation")
    pairs = sample["pairing"]
    assigned = sample["pairs"]
    require(assigned == features["pairs"] == audit["pairs"], "Pair counts differ")
    require(pairs["eligible"] == flow["total"]["first"]["eligible"] ==
            pairs["unpaired"] + pairs["capped"] + 2 * (assigned + sum(sample["discarded"].values())),
            "Missing eligible paper")
    roles = sample["roles"]
    require(set(roles) == set(audit["counts"]) == {"fit", "first", "second", "keyword", "title"},
            "Wrong roles")
    require(sum(r["pairs"] for r in roles.values()) == assigned and
            sum(r["journals"] for r in roles.values()) == sample["journals"] == pairs["with_pairs"],
            "Allocation totals differ")
    for name, group in audit["counts"].items():
        require(all(roles[name][k] == group[k] for k in ("pairs", "journals", "retained", "retained_journals")),
                "Journal audit differs")
    for name, size in (("fit", 15), ("first", 384), ("second", 384)):
        r = roles[name]
        require(r["pairs"] == size and 2 * r["journals"] >= size, "Teaching allocation")
    for name in ("keyword", "title"):
        r = roles[name]
        require(48 <= r["pairs"] and 24 <= r["journals"] <= r["pairs"] and
                24 <= r["retained"] <= r["pairs"] and 12 <= r["retained_journals"] <= r["journals"] and
                r["retained_journals"] <= r["retained"], "Assessment too small")
        require(max(r["prior_authors"], r["learning_authors"]) <= r["pairs"] - r["retained"] <=
                r["prior_authors"] + r["learning_authors"], "Incorrect author overlap")
        print(name, "pairs and journals", r["pairs"], r["journals"], "after author exclusion",
              r["retained"], r["retained_journals"])
    held = assigned - 783
    require(features["rows"] == dict(teaching=1566, support=held, target=held), "Feature counts differ")
    print("Index records", received["located"], "eligible", pairs["eligible"], "pairs", assigned)


def selection(directory, roots):
    data = roots["comparisons.json"]
    plan = json.loads(checked(directory, "selectors.lock", data["lock"]))
    require(plan["training"] == PUBLIC[directory.name]["training.json"], "Wrong training series")
    for source, slot in (("authors", "authoring.lock"), ("delivery", "delivery.lock")):
        require(PUBLIC[SERIES[0]][slot] == plan[source], "Wrong historical series")
    unmet = []
    for arm in ("shared", "displaced5", "withheld5", "initial", "regret"):
        report = data["gaps"][arm]
        gaps = report["different"]
        require(len(gaps) == 12 and all(0 <= n <= 6 for n in gaps), "Example budget")
        count, recent = [sum(v >= 2 for v in row) for row in (gaps, gaps[6:])]
        require(report["sufficient"] == count and report["recent"] == recent, "Selector counts")
        if count < (6 if arm == "shared" else 4):
            unmet.append("weak_" + arm)
        if arm == "shared" and recent < 3:
            unmet.append("weak_recent")
    require(unmet == data["unmet"] and data["passed"] == (not unmet), "Separation screen")
    adjacent = []
    for name in ("paired2", "paired3", "paired4", "paired5"):
        cell = data["adjacent"][name]
        differences = cell["different"]
        require(len(differences) == 12 and all(0 <= n <= 6 for n in differences), "No such example")
        adjacent.append(sum(v > 0 for v in differences))
        require(adjacent[-1] == cell["changed"], "Incorrect change count")
    require(data["persistence_possible"] == (min(adjacent) >= 6), "Missing transition")
    arms = {"initial", "shared", "paired2", "paired3", "paired4", "paired5", "displaced5", "withheld5", "regret"}
    seen = set()
    for row in data["experience"]:
        k = row["block"], row["arm"]
        require(k not in seen and 0 <= k[0] < 12 and k[1] in arms, "Repeated example assignment")
        seen.add(k)
        require(1 <= row["journals"] <= 6 and 1 <= row["distinct_examples"] <= 6, "Impossible examples")
        counts = row["counts"]
        require(set(counts) == {"harmful_return", "harmful_install", "missed", "other"}, "Missing class")
        require(all(type(n) is int and n >= 0 for n in counts.values()) and sum(counts.values()) == 6,
                "Missing teaching event")
    require(len(seen) == 108, "Incorrect number of selections")
    print("Blocks with a changed example at consecutive transitions", adjacent)
    return data["passed"]


def editing(directory, resample):
    roots = packet(directory)
    pins = PUBLIC[directory.name]
    intake(directory, roots)
    require(teaching(directory, roots) and selection(directory, roots), "Editing qualifications")
    counts = []
    for phase in ("one", "two"):
        pin = pins["closed_" + phase + ".lock"]
        run(directory, "meter_reader.py", "--check", phase, pin)
        closure = roots["closed_" + phase + ".lock"]
        body = json.loads(checked(directory, "charged_" + phase + ".json", closure["records"]))
        counts.append(charges(body["accounting"]))
        require(counts[-1][0] == 108, "Incorrect editing budget")
    result = roots["results.lock"]
    for name, key in result["public"].items():
        checked(directory, name, key)
    require(roots["signal.lock"]["results"] == pins["results.lock"] and
            roots["information_results.lock"]["results"] == pins["results.lock"] and
            roots["information_results.lock"]["grades"] == pins["signal.lock"], "Supplement mismatch")
    run(directory, "read_signal.py", pins["signal.lock"])
    run(directory, "read_information.py", pins["information_results.lock"])
    repeated = run(directory, "read_repeats.py", pins["results.lock"], capture=True)
    require(set(repeated) == {"keyword", "title"}, "Missing repeated input check")
    for panel in repeated.values():
        require(panel["initial"]["identical"] == 12 and panel["shared"]["identical"] == 2,
                "First request counts disagree")
    require(roots["exchanges.lock"]["results"] == pins["results.lock"], "Different study for list exchanges")
    run(directory, "read_exchanges.py", pins["exchanges.lock"])
    run(directory, "read_paired.py", pins["results.lock"], pins["histories.json"])
    if resample:
        run(directory, "read_effects.py", pins["results.lock"], numpy=True)
        run(directory, "history_coverage.py", "--read", pins["histories.json"], pins["results.lock"], numpy=True)
    choices = linked(directory, "decisions.lock", result["decisions"])
    opportunities = linked(directory, "opportunities.json", choices["agreement"])
    reports = json.loads(checked(directory, "estimates.json", result["public"]["estimates.json"]))
    require([p["endpoint"] for p in reports["panels"]] == ["keyword", "title"], "Missing endpoint")
    grouped = []
    for panel in reports["panels"]:
        rows = panel["tests"]
        limits = opportunities["endpoints"][panel["endpoint"]]["limits"]
        check_limits(rows, limits)
        groups = {}
        for case, size in (("ranking", 8), ("judgment", 8), ("history", 8),
                           ("sustained", 12), ("errors", 9), ("active", 15)):
            q = [v for v in rows if v["group"] == case]
            require(len(q) == size and sum(v["passed"] for v in q) == panel["passes"][case],
                    "Wrong comparison group")
            groups[case] = all(v["passed"] for v in q)
        require(groups == panel["all_passed"], "Incorrect group conclusion")
        grouped.append(groups)
        print(panel["endpoint"], sum(row["passed"] for row in rows), "of 60 contrasts passed")
    both = {k: a and grouped[1][k] for k, a in grouped[0].items()}
    better = both["ranking"] and both["judgment"]
    decisions = better and both["history"] and both["errors"]
    separate = roots["comparisons.json"]["persistence_possible"]
    sustained = decisions and separate and both["sustained"]
    require(dict(groups=both, improvement=better, decisions=decisions, sustained=sustained,
                 system=sustained and both["active"], adjacent_changed=separate) == reports["conclusion"],
            "Incorrect joint conclusion")
    print("Joint conclusions", reports["conclusion"])
    return tuple(sum(pair) for pair in zip(*counts, strict=True))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--resample", action="store_true", help="Also reconstruct paired draws with NumPy.")
    args = parser.parse_args(argv)
    print("Checking published assignments, failures and decisions", flush=True)
    first, earlier, last = [HOME / name for name in SERIES]
    old = decision_review(first, args.resample)
    first_screen(earlier)
    new = editing(last, args.resample)
    print("Three indexing studies. Total opportunities, valid programs, measured tokens",
          *(x + y for x, y in zip(old, new, strict=True)))
    print("Public numerical checks passed. Article selection and provider execution are outside this check.")


if __name__ == "__main__":
    main()
