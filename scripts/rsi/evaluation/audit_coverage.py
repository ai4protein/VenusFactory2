"""Audit the closed citation studies without a model, network access or an article archive."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
EARLY = ROOT/"docs"/"rsi"/"citation-refresh"
LATER = EARLY.parent/"evidence-availability"
EXTERNAL = EARLY.parent/"deposit-coverage"
STOP = "925c9e115911978e977eb470cb828d4d8f37908303bedeec1da6c3cf99dd08a7"
STATISTICS = "7e078bbb3c205e258b32c4230a3354afd752fbe2318b7c3d316d2a069ca53032"
PARTS = "2e0b828bdb519ebe3b0bb6dc2198cd6818f4aa7f9680bf93ddf7c2e82e73b298"
USAGE = "fcf4c38a50debc797a2ec19db7b0e01ad7af6b3e042a08afddee708acdd37ed8"
CREDIT = "71eba5b4410a0c83162d6ae0afdf529159f1d33513f232f2894594624cbb72c2"
LIMITS = "d259fbbe446ca73d7423281d039c435431159a138b51fc80f5d233a5868dfbb0"
DEPOSIT = "632a1c4c86bb53954d2221f8b2117fee8150705f7d1ee21496244ca167308813"
CLIENT = "3deffb3a17339f868ebefb8dda03d3e83164a56b96d44ac1d4881aaf6fa6630a"
SAMPLE = "02cce48633dec9788e9989c99da71736243eeab20d50970cd4a51277a91fd313"


def require(test, message):
    if not test:
        raise ValueError(message)


def content(root, name, key):
    require(name not in (".", "..", "") and Path(name).name == name, "expected one local file")
    path = root/name
    require(path.resolve() == path and path.is_file(), f"missing or aliased file {name}")
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == key, f"changed {name}, verify revision and LF line endings")
    return json.loads(raw)


def reconcile(row, parts):
    """Check each condition and round, including counts missing from the provider."""
    for field in ("n", "valid", "invalid", "confirmed_model", "confirmed_effort"):
        require(type(row[field]) is int and 0 <= row[field] <= row["n"], f"invalid {field}")
        require(sum(part[field] for part in parts) == row[field], f"mismatched {field}")
    for field in ("total_tokens", "input_tokens", "output_tokens", "cached_input_tokens",
                  "reasoning_output_tokens", "reconnects"):
        missing = sum(part["missing"][field] for part in parts)
        known = [part["measured"][field] for part in parts if part["measured"][field] is not None]
        measured = sum(known) if known else None
        require(row["missing"][field] == missing and row["measured"][field] == measured,
                f"inconsistent measurements for {field}")
        require(row["total"][field] == (None if missing else measured), f"inconsistent total for {field}")


def budget(data):
    """Each entry is counted once. Shared drafts precede the separate histories."""
    summary = data["aggregate"]
    expected = {"shared_g1", *(f"{a}_g{i}" for i in range(2, 6) for a in ("paired", "displaced", "withheld"))}
    require(set(data["cells"]) == expected, "unexpected round or condition")
    require(all(row["n"] == 12 for row in data["cells"].values()), "incomplete cell")
    for key in ("aggregate", "arms", "generations", "cells"):
        for row in ([summary] if key == "aggregate" else data[key].values()):
            require(all(type(row[k]) is int and row[k] >= 0 for k in ("n", "invalid", "valid"))
                    and row["n"] == row["valid"]+row["invalid"], "invalid count")
            tokens = row["total"]
            require(type(tokens["total_tokens"]) is int and tokens["total_tokens"] >= 0 and
                    row["missing"]["total_tokens"] == 0, "incomplete measured totals")
            for parent, child in (("input_tokens", "cached_input_tokens"),
                                  ("output_tokens", "reasoning_output_tokens")):
                if tokens[parent] is not None and tokens[child] is not None:
                    require(0 <= tokens[child] <= tokens[parent], "subtotals exceed totals")
            if tokens["input_tokens"] is not None and tokens["output_tokens"] is not None:
                require(tokens["total_tokens"] == tokens["input_tokens"]+tokens["output_tokens"],
                        "cached and reasoning counts are already included")
    require(summary["n"] == 156 and summary["valid"]+summary["invalid"] == 156, "incomplete assignments")
    require({k: v["n"] for k, v in data["arms"].items()} == {
        "shared": 12, "paired": 48, "displaced": 48, "withheld": 48}, "unbalanced conditions")
    require({k: v["n"] for k, v in data["generations"].items()} == {
        "1": 12, "2": 36, "3": 36, "4": 36, "5": 36}, "unbalanced rounds")
    cells = data["cells"]
    reconcile(summary, list(cells.values()))
    for arm, row in data["arms"].items():
        reconcile(row, [c for key, c in cells.items() if key.startswith(arm+"_g")])
    for number, row in data["generations"].items():
        reconcile(row, [c for key, c in cells.items() if key.endswith("_g"+number)])
    return summary


def execute(directory, name, *args, numpy=False):
    flags = ["-B", "-W", "error"] + ([] if numpy else ["-S"])
    subprocess.run([sys.executable, *flags, name, *args], cwd=directory, check=True, stdin=subprocess.DEVNULL)


def flag_counts(groups, outcomes):
    """Count constant journals and disagreements with the first observation."""
    zero = one = changed = earlier = later = 0
    require(len(groups) == len(outcomes) > 0, "unpaired journals")
    for group, final in zip(groups, outcomes, strict=True):
        known = group["known"]
        require(len(known) == len(final) == 4, "expected two sets of four")
        require(all(type(x) is int and x in (0, 1) for x in known + final), "invalid flag")
        earlier += sum(known)
        later += sum(final)
        zero += not any(known + final)
        one += all(known + final)
        changed += sum(x != known[0] for x in final)
    return zero, one, len(groups)-zero-one, changed, earlier, later


def show_flags(directory, measurement):
    release = content(directory, "outcomes.lock", measurement["release"])
    external = directory == EXTERNAL
    verified = content(directory, "decisions_replayed.lock", release["verified" if external else "replayed"])
    record = content(directory, "decisions.lock", verified["choices"])
    inputs = content(directory, "observations.lock", record["observed"])
    data = content(directory, "observations.json", inputs["observations"])
    labels = content(directory, "outcomes.json", release["outcomes"])
    if external:
        sets, targets = {"link": data["support"]}, {"link": labels}
        summaries = {"link": measurement["summary"]}
    else:
        sets, targets = data["tasks"], labels
        summaries = {k: value["summary"] for k, value in measurement["tasks"].items()}
    require(sets.keys() == targets.keys() == summaries.keys(), "unpaired task")
    for task, groups in sets.items():
        zero, one, mixed, changed, early, late = flag_counts(groups, targets[task])
        summary = summaries[task]
        require((len(groups), early, late) == (summary["positions"], summary["earlier"], summary["later"]),
                "mismatched flag totals")
        print("Journals with no, all or mixed flags", task, zero, one, mixed)
        print("Later flags differing from first", task, changed, "of", 4*len(groups))


def check_external(paths, repeat):
    execute(EXTERNAL, "check_deposit.py")
    report = content(EXTERNAL, "statistics.lock", DEPOSIT)
    require(report["primary"] == STATISTICS, "different transfer histories")
    measured = content(EXTERNAL, "measurements.lock", report["measurement"])
    require(measured["summary"]["cells"] == 25740, "external paths missing")
    show_flags(EXTERNAL, measured)
    flags = (["--paths"] if paths else [])+(["--resample"] if repeat else [])
    execute(EXTERNAL, "check_deposit_results.py", DEPOSIT, *flags, numpy=repeat)


def main(args=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--resample", action="store_true", help="Check intervals and replay the 16 possible outcomes per journal with NumPy.")
    cli.add_argument("--paths", action="store_true", help="Regenerate the writing packets and every decision.")
    opts = cli.parse_args(args)
    stop = content(EARLY, "intake.json", STOP)
    require(stop["sample"]["sufficient"] is False, "the earlier study has no assessment")
    execute(EARLY, "check_sample.py")
    execute(LATER, "check_coverage.py")
    inventory = content(LATER, "inventory.json", SAMPLE)
    groups = inventory["sample"]["sizes"]
    require(groups["supplements"] == 82 and groups["text"] == 133, "unexpected allocation")
    delivery = content(LATER, "writing.lock", CLIENT)
    require(delivery["slots"] == 156, "wrong writing budget")
    stats = content(LATER, "statistics.lock", STATISTICS)
    measured = content(LATER, "measurements.lock", stats["measured"])
    require(sum(v["summary"]["cells"] for v in measured["tasks"].values()) == 38700, "missing comparisons")
    flags = ["--resample"] if opts.resample else []
    execute(LATER, "verify_access_statistics.py", STATISTICS, *flags, numpy=opts.resample)
    execute(LATER, "check_public_access.py", stats["measured"], *(["--packets"] if opts.paths else []))
    execute(LATER, "check_access_parts.py", STATISTICS, PARTS, *(["--paths"] if opts.paths else []))
    execute(LATER, "check_error_cost.py", CREDIT, stats["measured"], *(["--paths"] if opts.paths else []))
    execute(LATER, "check_attainable.py", STATISTICS, LIMITS, *flags, numpy=opts.resample)
    show_flags(LATER, measured)
    check_external(opts.paths, opts.resample)
    if opts.paths:
        execute(LATER, "verify_access_score.py", stats["measured"])
    data = content(LATER, "usage.json", USAGE)
    total = budget(data)
    for label in ("shared", "paired", "displaced", "withheld"):
        row = data["arms"][label]
        print("Condition, attempts, valid, tokens", label, row["n"], row["valid"], row["total"]["total_tokens"])
    print("Writing attempts, valid, invalid, measured tokens", total["n"], total["valid"],
          total["invalid"], total["total"]["total_tokens"])
    print("Provider confirmation counts for model and effort", total["confirmed_model"], total["confirmed_effort"])
    print("Public checks passed. Original article linkage and provider execution require the private records.")


if __name__ == "__main__":
    main()
