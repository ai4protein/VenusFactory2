"""Inventory older studies without running models, importing results, or moving files."""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PILOT = ROOT / "docs/rsi/codex-fallback"
INDEX = ROOT / "docs/rsi/evidence-lab/legacy-inventory"
SUPPLEMENT = Path("bib-art/evolution/article/supplementary_data")
HISTORY = Path("bib-next/history")
MEASURES = ("tokens.csv", "decisions.csv", "all-events.csv")


def checksum(path):
    # Git on Windows can materialise the same repository text using CRLF.
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def read_csv(path):
    return list(csv.DictReader(io.StringIO(path.read_text(encoding="utf-8-sig"))))


def require(ok, why):
    if not ok:
        raise ValueError(why)


def pilot_inventory():
    calls, decisions, events = (read_csv(PILOT / name) for name in MEASURES)
    usage = json.loads((PILOT / "usage.json").read_text(encoding="utf8"))

    def key(row):
        return row["seed"], row["generation"]

    eligible = {key(r) for r in decisions if r["passed"] == "True"}
    require(len(set(map(key, decisions))) == len(decisions), "Repeated trajectory decision")
    require(set(map(key, events)) == eligible and len(events) == len(eligible), "Unpaired events")
    require(len({r["started_utc"] for r in calls}) == len(calls), "Review duplicate calls")
    require(
        [(r["route"], r["http"], r["finish_reason"], r["output_tokens"]) for r in calls if r["status"] == "failed"]
        == [("configured", "404", "", ""), ("router", "200", "length", "1400")],
        "Review the interpretation of failed calls",
    )
    completed_router = [r["actual_model"] for r in calls if r["status"] == "ok" and r["route"] == "router"]
    require(len(set(completed_router)) == len(completed_router) == 2, "Review the mixed-model interpretation")
    routes = {}
    for route, names in [("free", {"configured", "router"}), ("codex", {"codex"}), ("all", None)]:
        group = [r for r in calls if names is None or r["route"] in names]
        known = [int(r["total_tokens"]) for r in group if r["total_tokens"]]
        stats = {
            "attempts": len(group),
            "successful": sum(r["status"] == "ok" for r in group),
            "total_tokens": {"reported_sum": sum(known), "unknown": len(group) - len(known)},
        }
        require(all(usage[route][k] == v for k, v in stats.items()), "Usage ledger mismatch")
        routes[route] = {
            **stats,
            "failed": len(group) - stats["successful"],
            "measured_calls": len(known),
            "unknown_cost": sum(not r["cost_usd"] for r in group),
            "unknown_actual_model": sum(not r["actual_model"] for r in group),
        }
    outcomes = [float(r["stability"]) for r in events if r["codex_2"] == "True"]
    provenance = json.loads((PILOT / "provenance.json").read_text(encoding="utf8"))
    files = [*MEASURES, "usage.json", "provenance.json", "extension.md", "README.md"]
    return {
        "scope": "Europe PMC indexing pilot, exploratory single-decision evidence",
        "inputs": {f"docs/rsi/codex-fallback/{f}": checksum(PILOT / f) for f in files},
        "routes": routes,
        "failed_call_rows": [
            {"csv_line": i, "route": r["route"], "error": r["error"], "finish": r["finish_reason"],
             "total_tokens": int(r["total_tokens"]) if r["total_tokens"] else None}
            for i, r in enumerate(calls, 2) if r["status"] == "failed"
        ],
        "other_incidents_by_stage": {r["stage"]: r["attempts"] for r in provenance["other_failures"]},
        "client_versions": sorted({r["version"] for r in calls if r["version"]}),
        "model_checkpoint_verified": False,
        "decisions": len(decisions),
        "reasons": dict(Counter(r["reason"] for r in decisions)),
        "eligible": len(events),
        "eligible_seeds": len({r["seed"] for r in events}),
        "router_candidate_agrees_with_original": sum(r["router_2"] == r["v5"] for r in events),
        "selected_by_capped_support": len(outcomes),
        "stability_helped": sum(x > 0 for x in outcomes),
        "stability_harmed": sum(x < 0 for x in outcomes),
    }


def export_inventory(root):
    mirrors = {}
    for f in MEASURES:
        mirrors[f] = [PILOT / f, root / "scientist-codex-pilot" / f, root / SUPPLEMENT / f]
    counts_file = "historical-revision-counts.csv"
    for f in (counts_file, "historical-completion-patterns.csv"):
        mirrors[f] = [root / HISTORY / f, root / SUPPLEMENT / f]
    groups = {}
    for filename, paths in mirrors.items():
        require(all(p.read_bytes() == paths[0].read_bytes() for p in paths[1:]), f"Mirror mismatch in {filename}")
        groups[filename] = {
            "sha256_bytes": hashlib.sha256(paths[0].read_bytes()).hexdigest(),
            "copies": [("repo/" + p.relative_to(ROOT).as_posix()) if p.parent == PILOT
                       else ("exports/" + p.relative_to(root).as_posix()) for p in paths],
        }
    audit_path = root / HISTORY / "audit.json"
    audit = json.loads(audit_path.read_text(encoding="utf8"))
    hist = audit["historical_evidence"]
    require(
        hist["archived_prediction_digest"] != hist["diagnostic_prediction_digest"]
        and not hist["old_assessment_contains_row_values"] and len(hist["summary_metrics_exact"]) == 4,
        "Reassess the prediction evidence",
    )
    counts = read_csv(root / HISTORY / counts_file)
    cols = list(counts[0])[2:]
    sums = {col: sum(int(row[col]) for row in counts) for col in cols}
    require(sums["assigned"] == sums["development_complete"] + sums["budget_exhausted"], "Invalid counts")
    require(sums["assigned"] == sums["provisional_scores"] + sums["no_terminal_record"]
            + sums["no_verified_candidate_at_scoring"], "Invalid terminal counts")
    require(sums["independently_validated_scores"] == audit["final_audits_passed"] == 0
            and audit["verified_effect"] is None, "Reassess historical validation")
    return {
        "byte_identical_groups": groups,
        "history": {
            "source": "exports/bib-next/history/audit.json",
            "sha256_lf": checksum(audit_path),
            "study_status": audit["study_status"],
            "counts": sums,
            "prediction_digest_matches": hist["archived_prediction_digest"] == hist["diagnostic_prediction_digest"],
            "individual_predictions_available": hist["old_assessment_contains_row_values"],
            "cause": hist["cause_of_digest_difference"],
            "matching_summary_metrics": len(hist["summary_metrics_exact"]),
            "paired_score_effect": None,
        },
    }


def describe(index):
    pilot = index["pilot"]
    prior = index["exports"]["history"]["counts"]
    ledger = []
    for name, values in pilot["routes"].items():
        row = [name, *(values[k] for k in ("attempts", "successful", "failed", "measured_calls")),
               values["total_tokens"]["reported_sum"], values["unknown_actual_model"]]
        ledger.append("| " + " | ".join(map(str, row)) + " |")
    return f"""# Earlier research records

This logical archive leaves the source files in place. Its entries are ineligible for automatic promotion
or training in the evidence lab. The notebook reads its own frozen metadata. The manifest identifies
which historical observations remain useful for manual comparison.

## Literature screening pilot

| Route | Attempts | Completed | Failed | Metered | Reported tokens | Unknown model |
|---|---:|---:|---:|---:|---:|---:|
{chr(10).join(ledger)}

Free calls include the configured model and free router. The HTTP 404 has no usage record.
The truncated response consumed the 1,400-token output allowance. The remaining two free calls
completed with different underlying model identifiers. The desktop client version identifies the CLI
only. No dated checkpoint is verified. Unknown charges or tokens cannot be treated as zero.

Of {pilot["decisions"]} decisions, {pilot["eligible"]} were eligible across {pilot["eligible_seeds"]} seeds.
The free-router rule agreed with the original on {pilot["router_candidate_agrees_with_original"]} eligible decisions.
The capped support rule selected {pilot["selected_by_capped_support"]} reversals, of which
{pilot["stability_helped"]} helped and {pilot["stability_harmed"]} harmed stability screening.
These paired effects are useful for failure analysis. The exploratory extension reused the same sample,
with different generation budgets and model choices. It cannot establish a provider ranking or sustained improvement.

## Earlier revision study

Development completed on {prior["development_complete"]}/{prior["assigned"]} assignments and exhausted
the budget on {prior["budget_exhausted"]}. The same assignments had {prior["provisional_scores"]} provisional
scores, {prior["no_verified_candidate_at_scoring"]} unavailable candidates at scoring and
{prior["no_terminal_record"]} missing terminal records. There were {prior["independently_validated_scores"]}
independently validated scores. Summary measures agreed while the prediction digest differed.
Missing individual predictions preclude estimating the numerical discrepancy. Retain workflow counts only.

## Provenance and verification

The adjacent JSON identifies the paths and hashes. Three copies of each screening CSV and two copies
of each historical count table matched byte for byte during inventory. Count each group once.
The separate incident counts refer to collection and verification, outside the model-call denominator.

Run `python scripts/evidence_lab/archive_history.py` to check the repository records and rendering.
For a full comparison append `--exports-root PATH` pointing to the directory containing the original
exports. Only an explicit `--write` with all exports present regenerates the two inventory files.
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exports-root", type=Path)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    src = INDEX.with_suffix(".json")
    doc = INDEX.with_suffix(".md")
    if args.write and args.exports_root is None:
        parser.error("--write requires --exports-root")
    local = pilot_inventory()
    prior = json.loads(src.read_text(encoding="utf8")) if not args.write else {}
    exports = export_inventory(args.exports_root) if args.exports_root else prior["exports"]
    index = {"automatic_evidence": False, "repository_hashes": "SHA-256 with LF line endings",
             "pilot": local, "exports": exports}
    note = describe(index)
    if args.write:
        src.parent.mkdir(parents=True, exist_ok=True)
        src.write_text(json.dumps(index, indent=2, ensure_ascii=False) + "\n", encoding="utf8", newline="\n")
        doc.write_text(note, encoding="utf8", newline="\n")
    else:
        require(index == prior and doc.read_text(encoding="utf8") == note, "Inventory mismatch")
    print("Repository verified.", "Exports verified." if args.exports_root else "External exports not rechecked.")


if __name__ == "__main__":
    main()
