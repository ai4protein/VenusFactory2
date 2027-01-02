"""Reconcile the two stopped revision studies using only published counts."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[3]
AREA = ROOT / "docs/rsi/revision-alerts"
STOP = "1649d038c03788a3ecb60ffadafff766c1e2890582874d10facfc73fc8defa27"
sys.path.insert(0, str(AREA))

import first_frame
import intake_readback as intake
from source import read, require, sha


def verify_gate(admission, roles, parts, status):
    require(set(admission) == {"admitted", "events", "failures", "method", "partition"})
    require(admission["admitted"] is False and roles["sufficient"] is True)
    require(set(parts["contents"]) == {"teaching.local", "support.local", "targets.local"})
    require(len(set(parts["contents"].values())) == 3)
    require(admission["partition"] == status["records"]["partitions.json"])
    require(parts["eligibility"] == status["records"]["eligibility.json"])
    require(admission["method"] == status["records"]["ADMISSION.md"])
    counts = [roles["fit"], roles["bank"], *roles["teaching"]]
    failures = []
    for i, (pair, n, minimum) in enumerate(zip(admission["events"], counts, [16, 0, 6, 6, 6, 6], strict=True)):
        require(len(pair) == 2 and sum(map(intake.count, pair)) == n)
        if min(pair) < minimum:
            failures.append(("fit" if i == 0 else f"wave {i-1}")+" event count")
    require(failures and admission["failures"] == failures)
    require(status["status"] == "stopped before fitting")
    require(all(intake.count(status[k]) == 0 for k in ("scored", "requests", "model_tokens")))
    reserved = {k: v["targets"] for k, v in roles["evaluation"].items()}
    require(status["reserved"] == reserved)
    return sum(counts), sum(reserved.values())


def verify_trace(trace, admission, sources):
    windows = trace["periods"]
    require(set(windows) == {"2020-H1", "2021-Q1", "2021-Q2", "2021-Q3", "2021-Q4"})
    require(admission["events"] == trace["allocated"])
    require(set(trace["direct_sources"]) == set(sources))
    total = Counter()
    for period, row in windows.items():
        for v in row.values():
            intake.count(v)
        require(row["papers"] == row["direct"] + row["no_direct_contact"])
        require(row["events"] == row["events_matched"] + row["events_without_contact"])
        require(row["events"] <= row["any_v2"] <= row["papers"])
        require(row["initial_match"] <= row["direct"])
        require(row["events_matched"] <= row["direct"] and row["events_without_contact"] == 0)
        position = 0 if period == "2020-H1" else int(period[-1])+1
        expected = trace["allocated"][position][1]
        if position == 0:
            expected += trace["allocated"][1][1]
        require(expected <= row["no_direct_contact"])
        total.update(row)
    require(dict(total) == trace["total"])
    require(total["events"] > 0 and sum(p for p, _ in trace["allocated"]) == 0)
    primary = trace["primary"]
    require(set(primary["versions"]) == {"2016", "2017", "2018", "2020", "2021", "2022"})
    require(intake.counts(primary["versions"]) == 86083)
    (outside, unseen), (inside, seen) = primary["by_membership"]
    require(sum(map(intake.count, (outside, unseen, inside, seen))) == total["papers"])
    require(unseen == 0 and seen == total["events"] and inside+seen <= total["direct"])
    sources_seen = Counter()
    for names, n in trace["overlaps"].items():
        require(intake.count(n) > 0)
        group = names.split("+")
        require(group == sorted(set(group)) and set(group) <= set(sources) and "preprints" in group)
        for name in group:
            sources_seen[name] += n
    require(intake.counts(trace["overlaps"]) == total["events"])
    for name, row in trace["direct_sources"].items():
        require(row.get("events", 0) == sources_seen[name])
        require(row.get("exclusive", 0) == trace["overlaps"].get(name, 0))
        require(row.get("total", 0) <= sources[name])
        if row:
            for v in row.values():
                intake.count(v)
            require(row["v1_doi"] <= min(row["events_doi"], row["from_v1"]))
            require(max(row["events_doi"], row["from_v1"]) <= row["events"] <= row["total"])
    preprints = trace["direct_sources"]["preprints"]
    require(preprints["v1_doi"] == seen and preprints["total"] >= inside+seen)
    return dict(papers=total["papers"], events=seen, unmatched_events=unseen,
                unmatched_papers=total["no_direct_contact"], preprints_only=preprints["exclusive"])


def audit():
    require(first_frame.AREA == intake.AREA == AREA)
    status = read(AREA/"stop.json", STOP)
    material = status["records"]
    for name, digest in material.items():
        path = AREA/name
        require(path.parent == AREA and path.resolve() == path and sha(path.read_bytes()) == digest)
    first = read(AREA/"first_frame.json")
    original = first_frame.verify(read(AREA/"first_collection.json"), first)
    pages, links, roles = intake.audit(material["collection.json"], material["eligibility.json"])
    started, replay = status["admission_check"], status["post_hoc_check"]
    require(started["status"] == replay["status"] == 0)
    require(intake.stamp(started["ended"]) < intake.stamp(replay["started"]))
    admission = read(AREA/"admission.json")
    development, reserved = verify_gate(admission, roles, read(AREA/"partitions.json"), status)
    trace = read(AREA/"development_trace.json")
    require(trace["manifest"] == read(AREA/"collection.json")["manifest"])
    for key, source in (("partitions", "partitions.json"), ("admission", "admission.json")):
        require(trace[key] == material[source])
    analysis = verify_trace(trace, admission, links["hits"])
    forbidden = {"design.lock", "scores.json", "forecasts.lock", "usage.json", "statistics.json"}
    require(all(not (AREA/n).exists() for n in forbidden))
    for pattern in ("packet_g*", "delivery_g*", "charges_g*", "verified_g*", "*.local"):
        require(not any(AREA.glob(pattern)))
    return dict(first_repeats=original["excess"], pages=pages["pages"], attempts=pages["attempts"],
                assigned_development=development, development_events=0, reserved=reserved,
                failures=admission["failures"], diagnostic=analysis, scored=status["scored"],
                requests=status["requests"], model_tokens=status["model_tokens"], status=status["status"])


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--json", action="store_true", help="Print the public checks as JSON")
    args = cli.parse_args()
    result = audit()
    if args.json:
        print(json.dumps(result, sort_keys=True))
        return
    print("First intake stopped on", result["first_repeats"], "repeated DOI and version pairs.")
    print("Second intake", result["status"]+".")
    data = result["diagnostic"]
    print("In the development windows,", data["events"], "of", data["papers"],
          "had a revision. All matched earlier deposits.")
    print("After exclusions, zero events among", result["assigned_development"], "assigned papers.")
    print(result["reserved"], "reserved targets. No scores, model requests or model tokens.")


if __name__ == "__main__":
    main()
