"""Paired, locked-path comparisons on the primary sample and the disjoint 2025 reserve."""
from __future__ import annotations

import argparse
from collections import Counter
import csv
import io
import json

from . import analyze_feedback as analysis, original
from .run_feedback import BASE, SERIES, check, fb, run, sha


def reserve(primary, directory):
    raw = (directory / "records.csv").read_bytes()
    meta = json.loads((directory / "provenance.json").read_bytes())
    check(meta["sha256"] == sha(raw), "Reserve checksum")
    rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
    earlier = {r.id for sample in primary.values() for r in sample}
    fresh = {r["id"] for r in rows}
    check(len(rows) == len(fresh) == 300 and not earlier.intersection(fresh), "Repeated reserve record")
    counts = Counter((r["panel"], r["field"], int(r["year"])) for r in rows)
    required = {(panel, r.field, fb.HOLDOUT) for (panel, _), sample in primary.items() for r in sample}
    check(counts == dict.fromkeys(required, 50), "Mismatched reserve frame")
    data = {}
    for (panel, endpoint), sample in primary.items():
        new = [fb.engine.Article(r["id"], int(r["year"]), r["field"], r["journal"], int(r["words"]),
                                 int(r["question"]), int(r["colon"]), int(r[endpoint]))
               for r in rows if r["panel"] == panel]
        check(all(r.journal and r.words > 0 and r.question in (0, 1) and r.colon in (0, 1)
                  and r.label in (0, 1) for r in new), "Invalid reserve row")
        data[panel, endpoint] = [r for r in sample if r.year < fb.HOLDOUT] + new
    return data


def tables():
    other = BASE / "reserve"
    paths, receipts = run(original.BASE, design=original)
    initial = run(BASE)
    primary = {(p, e): fb.load(BASE, p, e, locked=True) for p in fb.PANELS for e in fb.ENDPOINTS}
    external = reserve(primary, other)
    out = {}
    for name, data, series, (histories, calls), folder in [
        ("", primary, original.SERIES, (paths, receipts), original.BASE),
        ("original_", external, original.SERIES, (paths, receipts), other),
        ("adaptive_", external, SERIES, initial, other),
    ]:
        decisions, usage, trajectories, vectors, _ = analysis.rows_and_effects(
            histories, calls, data, series=series)
        out[folder / (name + "paths.csv")] = analysis.as_csv(trajectories)
        out[folder / (name + "contrasts.csv")] = analysis.as_csv(list(analysis.effects(vectors, series=series)))
        if not name:
            shadow = {h["slot"]: h["shadow_adaptive"] for path in paths.values() for h in path}
            for row in decisions:
                check(row.pop("previous_rule") == row["decision"], "Unexpected follow-up action")
                row["shadow_adaptive"] = shadow[row["slot"]]
            out[folder / "decisions.csv"] = analysis.as_csv(decisions)
            out[folder / "usage.csv"] = analysis.as_csv(usage)
            totals = analysis.budget(usage, pairs=len(series))
            out[folder / "accounting.json"] = json.dumps(totals, indent=2, sort_keys=True) + "\n"
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Create tables without replacing prior outputs")
    args = parser.parse_args()
    for path, text in tables().items():
        if args.write:
            with path.open("x", encoding="utf8", newline="\n") as stream:
                stream.write(text)
        else:
            check(path.read_text(encoding="utf8") == text, f"Mismatch in {path}")
        if "contrasts" in path.name:
            print(path.name, "checkpoint, active contrast (SE), proposal contrast (SE), in millionths")
            for r in csv.DictReader(io.StringIO(text)):
                if r["section"] == "all" or r["checkpoint"] == "4":
                    print(r["section"], r["checkpoint"], *(round(float(r[k])*1e6, 2) for k in (
                        "active_difference", "active_difference_se", "proposal_difference", "proposal_difference_se")))


if __name__ == "__main__":
    main()
