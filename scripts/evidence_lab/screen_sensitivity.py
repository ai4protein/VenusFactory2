"""Post hoc family partitions of paired recall gains. No fitting or policy changes."""
from __future__ import annotations

import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import combinations
import json
from math import comb
from pathlib import Path
from statistics import mean

from . import screen_diagnostic as diagnostic

ROOT = Path(__file__).resolve().parents[2]
BASE = diagnostic.trials.BASE
SIZES = (4, 3, 2, 3)
ANALYSIS_FILES = ("docs/rsi/screening-study/dispatch.json", "docs/rsi/screening-study/methods_review.md",
                  "scripts/evidence_lab/score_screening.py", "scripts/evidence_lab/screen_release.py",
                  "tests/rsi/test_score_screening.py")
check = diagnostic.trials.runner.check


def validate():
    """Verify both local locks and replay all diagnostic entries before using their gains."""
    paths = [BASE / name for name in ("locked.json", "analysis_lock.json", "diagnostic.json")]
    check(all(p.is_file() for p in paths), "Missing lock or diagnostic")
    hashes = json.loads(paths[1].read_bytes())["lf_hashes"]
    check(set(hashes) == set(ANALYSIS_FILES), "Unexpected analysis files")
    for name, digest in hashes.items():
        check(sha256((ROOT / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest() == digest,
              "Analysis input changed")
    # The original replay verifies the dispatch, all 60 receipts and every ranking file.
    records = json.loads(paths[2].read_bytes())
    check(records == diagnostic.replay(), "Diagnostic differs from sealed replay")
    return records, {p.name: sha256(p.read_bytes()).hexdigest() for p in paths}


def sign(total, scale):
    """Use the primary tie convention on a mean with numerator total and divisor scale."""
    return 0 if abs(total) * 10**12 < scale else 1 if total > 0 else -1


def partition(vectors, k):
    """Exhaust all k-subsets, retaining dependence across proposals on the same split."""
    names = sorted(vectors)
    check(bool(names), "Missing proposals")
    families = sorted(vectors[names[0]])
    n = len(families)
    check(0 < k < n and all(sorted(v) == families for v in vectors.values()), "Invalid family partition")
    # All input numbers are binary floats. Integer sums with one common power-of-two
    # denominator avoid sign changes from rounding in subtraction of the subset sum.
    gains = [[Fraction(vectors[name][f]) for f in families] for name in names]
    check(all(abs(v) <= 1 for row in gains for v in row), "Recall gain outside [-1,1]")
    scale = max(v.denominator for row in gains for v in row)
    units = [[int(v * scale) for v in row] for row in gains]
    a_scale, b_scale = k * scale, (n - k) * scale
    counts = [Counter() for _ in names]
    streams = [(row, sum(row), count) for row, count in zip(units, counts)]
    joint = Counter()
    for subset in combinations(range(n), k):
        reversals = 0
        for values, total, c in streams:
            a = sum(values[i] for i in subset)
            b = total - a
            left, right = sign(a, a_scale), sign(b, b_scale)
            if left * right == -1:
                c["opposite"] += 1
                c["opposite_loss"] += abs(b)
                reversals += 1
            elif left * right == 1:
                c["same"] += 1
            elif right == 0:
                c["both_tie" if left == 0 else "remainder_tie"] += 1
            else:
                c["subset_tie"] += 1
                c["tie_keep_loss"] += max(0, b)
                c["tie_abs"] += abs(b)
        joint[reversals] += 1
    splits = comb(n, k)
    check(sum(joint.values()) == splits, "Incomplete enumeration")
    outcomes = {}
    for name, c in zip(names, counts):
        freq = {key: c[key] for key in ("opposite", "same", "subset_tie", "remainder_tie", "both_tie")}
        check(sum(freq.values()) == splits, "Unclassified split")
        divisor = splits * b_scale
        outcomes[name] = dict(counts=freq, opposite=c["opposite"]/splits, same=c["same"]/splits,
                              tie=(splits - c["same"] - c["opposite"])/splits,
                              regret=(c["opposite_loss"] + c["tie_keep_loss"])/divisor,
                              opposite_cost=c["opposite_loss"]/divisor,
                              half_tie_regret=(2*c["opposite_loss"] + c["tie_abs"])/(2*divisor))
    return dict(k=k, remainder=n-k, subsets=splits,
                joint_opposite_counts=[joint[i] for i in range(len(names)+1)],
                per_proposal=outcomes, average=average(outcomes.values()))


def average(items):
    return {k: mean(item[k] for item in items)
            for k in ("opposite", "same", "tie", "regret", "opposite_cost", "half_tie_regret")}


def study():
    records, provenance = validate()
    reviews = json.loads((BASE / "corpus.json").read_bytes())["reviews"]
    held = [r for r in reviews.values() if r["status"] == "use" and r["group"] == "test"]
    families = {r["family"] for r in held}
    audit = {}
    for g, k in enumerate(SIZES, 1):
        rows = [r for r in records if r["arm"] == "feedback" and r["generation"] == g]
        check(len(rows) == 6 and {r["chain"] for r in rows} == set(range(1, 7)), "Missing chain")
        sample = [r for r in reviews.values() if r["status"] == "use" and r["group"] == f"g{g}-feedback"]
        sources = {r["family"] for r in sample}
        check(len(sources) == k and not sources & families, "Incorrect development panels")
        check(all(set(r["by_family"]["unseen"]) == families and set(r["by_family"]["feedback"]) == sources
                  for r in rows), "Wrong feedback or test families")
        vectors = {r["slot"]: r["by_family"]["unseen"] for r in rows}
        check(len(vectors) == 6, "Repeated proposal ID")
        observed = Counter()
        for r in rows:
            product = sign(r["future"], 1) * sign(r["unseen"], 1)
            observed[("same" if product > 0 else "opposite" if product < 0 else "tie")] += 1
        audit[f"G{g}"] = dict(development_reviews=len(sample), development_families=k,
                              observed_development_vs_test=dict(observed),
                              matched_size=partition(vectors, k), six=partition(vectors, 6))
    overall = {key: average([row[key]["average"] for row in audit.values()]) for key in ("matched_size", "six")}
    return dict(design="post hoc, fixed proposals, exhaustive splits of unseen families",
                files=provenance, units="fractions of splits and fractions of recall",
                test_families=len(families), test_reviews=len(held), chains=6, proposals=24,
                generations=audit, overall=overall)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true", help="Create a new diagnostic without overwriting any file")
    args = cli.parse_args()
    target = BASE / "sensitivity.json"
    report = study()
    if args.write:
        diagnostic.trials.runner.save(target, report)
    check(json.loads(target.read_bytes()) == report, "Sensitivity report differs")
    print(json.dumps(report["overall"], indent=2))
