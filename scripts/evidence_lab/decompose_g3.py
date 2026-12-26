"""Retrospective, fixed-path contrasts of archived publication-metadata searches.

Run as python -B -m scripts.evidence_lab.decompose_g3. No model calls or fitting
to held-out labels. Output contains summary statistics and no article identifiers.
"""
from __future__ import annotations

import csv
from collections import Counter, defaultdict
from fractions import Fraction
from hashlib import sha256
from itertools import combinations
import json
import math

if __package__:
    from . import crosscheck as cc
else:
    import crosscheck as cc

OUTPUT = cc.ROOT / "docs/rsi/feedback-study"
COMPONENTS = ("partitions", "prior", "risk", "quantile", "threshold")
SERIES = {"review_indexing": "review_indexing", "ssh_repeat": "review_indexing",
          "open_access": "open_access"}


def difference(first, second):
    return {uid: value - second[uid] for uid, value in first.items()}


def paired(rows, deltas):
    return cc.paired(rows, deltas, defaultdict(Fraction))


def shapley(values, changed):
    """Allocate each article's gain by averaging marginal gains over all orders."""
    base = values[frozenset()]
    parts = {name: dict.fromkeys(base, Fraction()) for name in COMPONENTS}
    for name in changed:
        others = [other for other in changed if other != name]
        for k in range(len(changed)):
            weight = Fraction(1, len(changed) * math.comb(len(others), k))
            for subset in combinations(others, k):
                keys = frozenset(subset)
                delta = difference(values[keys | {name}], values[keys])
                for uid in base:
                    parts[name][uid] += weight * delta[uid]
    for uid in base:
        cc.check(sum(part[uid] for part in parts.values()) == values[frozenset(changed)][uid] - base[uid],
                 "Per-article allocation mismatch")
    return parts


def clustered(rows, deltas):
    totals, sizes = defaultdict(Fraction), Counter()
    for row in rows:
        totals[row["journal"]] += deltas[row["id"]]
        sizes[row["journal"]] += 1
    return totals, sizes


def leverage(rows, deltas):
    """One-journal deletions with fitted probabilities held fixed."""
    totals, counts = clustered(rows, deltas)
    total = sum(totals.values())
    left = [(total - value) / (len(rows) - counts[key]) for key, value in totals.items()]
    weights = sorted(map(abs, totals.values()), reverse=True)
    return {"minimum": float(min(left)), "maximum": float(max(left)),
            "sign_reversals": sum(total * v < 0 for v in left),
            "at_or_below_floor": sum(v <= cc.TOL for v in left),
            "top_five_absolute_share": float(sum(weights[:5]) / sum(weights)) if any(weights) else None}


def retrospective_rule(history, audit_deletions):
    """Apply the later rule at G3 only, retaining the historical G2 parent."""
    prior = [entry for entry in history[:-1] if entry["gate"]["gain"] > cc.TOL]
    failures = sum(entry["audit"]["gain"] <= cc.TOL for entry in prior)
    probability = (1 + failures) / (2 + len(prior))
    item = history[-1]
    gate, audit = item["gate"], item["audit"]
    gate_multiplier = max(item["parent"]["threshold"], 2 * probability - 1, 0)
    gate_pass = gate["gain"] > max(cc.TOL, gate_multiplier * gate["se"])
    signals = {"nonpositive": audit["gain"] <= cc.TOL,
               "single_journal": audit_deletions["minimum"] <= cc.TOL,
               "below_or_at_margin": audit["gain"] <= 2 * probability * audit["se"]}
    action = "reject" if not gate_pass else "rollback" if any(signals.values()) else "accept"
    changed = {key: gate[key]["selected"] != audit[key]["selected"]
               for key in ("reference_search", "candidate_search")}
    return {"prior_positive_gates": len(prior), "prior_nonpositive_audits": failures,
            "failure_probability": probability, "gate_multiplier": gate_multiplier,
            "audit_multiplier": 2 * probability, "gate_pass": gate_pass, "audit_flags": signals,
            "gate_to_audit_winner_changed": changed, "action": action}


def fixed(rows, target, year, policy, cutoff, partition, evaluation_year):
    """Fit using training labels alone and return losses on the requested year."""
    train = [r for r in rows if r["year"] < year - 1]
    prior = Fraction(str(policy["prior"]))
    overall = Fraction(sum(r[target] for r in train), len(train))
    fields = [] if partition == "constant" else partition.split("+")

    def key(r):
        return tuple((r["words"] > cutoff) if col == "words" else r[col] for col in fields)

    totals = Counter(key(r) for r in train)
    hits = Counter(key(r) for r in train if r[target])
    prob = {k: (hits[k] + prior * overall) / (n + prior) for k, n in totals.items()}
    return {r["id"]: (prob.get(key(r), overall) - r[target])**2
            for r in rows if r["year"] == evaluation_year}


def selection(rows, target, year, spec, fitted):
    """Re-rank after deleting each calibration journal, keeping training fixed."""
    trace = fitted.trace
    selected = trace["selected"]
    cutoff = trace["cutoff"]
    cc.check(fixed(rows, target, year, spec, cutoff, selected, year) == fitted.losses, "Winner mismatch")
    cal = [r for r in rows if r["year"] == year - 1]
    base = fixed(rows, target, year, spec, cutoff, "constant", year - 1)
    scores = {"constant": 0.0}
    alternatives = {r["journal"]: ("constant", 0.0) for r in cal}
    for trial in trace["trials"]:
        name = trial["features"]
        delta = difference(base, fixed(rows, target, year, spec, cutoff, name, year - 1))
        summary = paired(cal, delta)
        cc.check(all(summary[k] == trial[k] for k in summary), "Calibration replay differs")
        scores[name] = trial["score"]
        totals, sizes = clustered(cal, delta)
        contributions = {k: float(v) for k, v in totals.items()}
        m = len(contributions) - 1
        total = math.fsum(contributions.values())
        for omit, previous in alternatives.items():
            n = len(cal) - sizes[omit]
            mean = (total - contributions[omit]) / n
            ss = math.fsum((v - sizes[j] * mean)**2 for j, v in contributions.items() if j != omit)
            score = mean - spec["risk"] * math.sqrt(ss * m / (m - 1)) / n
            if score > previous[1] + cc.TOL:
                alternatives[omit] = (name, score)
    return {"selected": selected, "scores": scores,
            "margin": scores[selected] - max(v for k, v in scores.items() if k != selected),
            "calibration_journals": len(alternatives),
            "changed_winner_deletions": sum(name != selected for name, _ in alternatives.values())}


def contrast(rows, target, year, old, proposed, accepted, audit_pair):
    sample = [r for r in rows if r["year"] == year]
    changed = [name for name in COMPONENTS if old[name] != proposed[name]]
    ref = cc.search(rows, target, year, old)
    base = cc.search(rows, target, year, cc.START)
    values, swaps, proposal = {}, {}, ref
    for k in range(len(changed) + 1):
        for subset in combinations(changed, k):
            hybrid = {**old, **{name: proposed[name] for name in subset}}
            fit = cc.search(rows, target, year, hybrid) if subset else ref
            if k == len(changed):
                proposal = fit
            deltas = difference(ref.losses, fit.losses)
            values[frozenset(subset)] = deltas
            swaps[",".join(subset) or "none"] = {"selected": fit.trace["selected"], **paired(sample, deltas)}
    delta = values[frozenset(changed)]
    shares = shapley(values, changed)
    chosen = proposal if accepted else ref
    out = {
        "year": year, "fit_n": ref.trace["train_n"], "calibration_n": ref.trace["calibration_n"],
        "G2": selection(rows, target, year, old, ref),
        "proposal": selection(rows, target, year, proposed, proposal),
        "proposal_vs_G2": paired(sample, delta),
        "active_vs_G2": cc.paired(sample, ref.losses, chosen.losses),
        "G2_vs_founder": cc.paired(sample, base.losses, ref.losses),
        "active_vs_founder": cc.paired(sample, base.losses, chosen.losses),
        "swaps": swaps, "contributions": {k: paired(sample, v) for k, v in shares.items()},
        "journal_deletion": leverage(sample, delta),
    }
    if year == 2025:
        frozen = [fixed(rows, target, year, spec, fit.trace["cutoff"], name, year)
                  for spec, fit, name in zip((old, proposed), (ref, proposal), audit_pair, strict=True)]
        locked_delta = difference(*frozen)
        out.update(audit_winners_refit=paired(sample, locked_delta),
                   G2_gain_from_reranking=cc.paired(sample, frozen[0], ref.losses),
                   proposal_gain_from_reranking=cc.paired(sample, frozen[1], proposal.losses),
                   reranked_minus_frozen=paired(sample, difference(delta, locked_delta)))
        out["by_field"] = {field: paired([r for r in sample if r["field"] == field], delta)
                           for field in sorted({r["field"] for r in sample})}
        out["by_question_mark"] = {}
        for q in (0, 1):
            ids = [r["id"] for r in sample if r["question"] == q]
            out["by_question_mark"][str(q)] = {"n": len(ids),
                "contribution_to_total_gain": float(sum(delta[i] for i in ids) / len(sample)),
                "contribution_to_partition_gain": float(sum(shares["partitions"][i] for i in ids) / len(sample))}
    return out


def diagnose():
    original, digest = cc.records(cc.SOURCE, range(2017, 2026))
    external, digest2 = cc.records(cc.REPORT / "external", range(2022, 2026))
    cc.check(len({r["id"] for r in original + external}) == len(original + external), "Overlapping articles")
    output = {"quantity": "G2 Brier loss minus proposed G3 loss, unless otherwise indicated",
              "original_sha256": digest, "external_sha256": digest2, "series": {}}
    for key, topic in SERIES.items():
        raw = (cc.REPORT / f"{key}.json").read_bytes()
        chain = json.loads(raw)
        cc.check([r["step"] for r in chain] == ["agent", "scientist", "scientist", "scientist", "researcher"],
                 "Invalid series")
        parent = None
        for record in chain:
            cc.check(record["topic"] == topic and record["snapshot"] == digest and record["parent_id"] == parent,
                     "Broken lineage")
            parent = record["id"]
        target = cc.TOPICS[topic]
        states, history, _ = cc.generations(chain, original, target)
        old, proposed = states[2], history[-1]["proposed"]
        decision = history[-1]["decision"]
        audit = history[-1]["audit"]
        winners = [audit[k]["selected"] for k in ("reference_search", "candidate_search")]
        result = {"sha256": sha256(raw).hexdigest(), "topic": topic, "G2": old, "proposed_G3": proposed,
                  "decision": decision, "decision_path": [r["decision"] for r in history], "phases": {}}
        for phase, panel, year in (("gate", original, 2023), ("audit", original, 2024),
                                   ("original", original, 2025), ("external", external, 2025)):
            data = contrast(panel, target, year, old, proposed, decision == "accept", winners)
            if year < 2025:
                cc.check(all(history[-1][phase][k] == v for k, v in data["proposal_vs_G2"].items()),
                         "Decision replay differs")
            result["phases"][phase] = data
        result["retrospective_rule"] = retrospective_rule(history, result["phases"]["audit"]["journal_deletion"])
        output["series"][key] = result
    return output


def write(results, directory=OUTPUT):
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "diagnosis.json").write_text(json.dumps(results, sort_keys=True, indent=2, allow_nan=False)
                                               + "\n", encoding="utf8", newline="\n")
    with (directory / "diagnosis.csv").open("w", encoding="utf8", newline="") as file:
        writer = None
        for series, result in results["series"].items():
            for phase, view in result["phases"].items():
                row = {"series": series, "phase": phase, "year": view["year"], "decision": result["decision"],
                       "retrospective_action": result["retrospective_rule"]["action"],
                       "G2_selected": view["G2"]["selected"], "proposal_selected": view["proposal"]["selected"],
                       **view["proposal_vs_G2"], "active_gain": view["active_vs_G2"]["gain"],
                       "active_gain_over_founder": view["active_vs_founder"]["gain"]}
                for name, summary in view["contributions"].items():
                    row[name], row[name + "_se"] = summary["gain"], summary["se"]
                row.update(view["journal_deletion"])
                for role in ("G2", "proposal"):
                    row[role + "_calibration_journals"] = view[role]["calibration_journals"]
                    row[role + "_winner_changes"] = view[role]["changed_winner_deletions"]
                    row[role + "_margin"] = view[role]["margin"]
                for key in ("audit_winners_refit", "reranked_minus_frozen"):
                    row[key] = view.get(key, {}).get("gain")
                    row[key + "_se"] = view.get(key, {}).get("se")
                if writer is None:
                    writer = csv.DictWriter(file, fieldnames=row.keys(), lineterminator="\n")
                    writer.writeheader()
                writer.writerow(row)


if __name__ == "__main__":
    from pathlib import Path
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as work:
        write(diagnose(), Path(work))
        for filename in ("diagnosis.csv", "diagnosis.json"):
            if (Path(work) / filename).read_bytes() != (OUTPUT / filename).read_bytes():
                raise ValueError("Recalculation differs in " + filename)
            print("verified", filename)
