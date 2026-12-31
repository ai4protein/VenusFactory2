"""Recheck the released indexing studies without articles, credentials or a model."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HOME = Path(__file__).resolve().parents[3] / "docs" / "rsi"
SERIES = ("curation-adaptation", "common-edit")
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


def run(directory, script, *args, numpy=False):
    command = [sys.executable, "-B", "-W", "error"]
    if not numpy:
        command.append("-S")
    subprocess.run([*command, script, *args], cwd=directory, stdin=subprocess.DEVNULL, check=True)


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


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--resample", action="store_true", help="Also reconstruct paired draws with NumPy.")
    args = parser.parse_args(argv)
    print("Checking published assignments, failures and decisions", flush=True)
    first, earlier = [HOME / name for name in SERIES]
    old = decision_review(first, args.resample)
    first_screen(earlier)
    print("Two indexing studies. Total opportunities, valid programs, measured tokens", *old)
    print("Public numerical checks passed. Article selection and provider execution are outside this check.")


if __name__ == "__main__":
    main()
