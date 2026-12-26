"""Paired, bounded searches on article metadata. A policy is data, never executable text."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
import csv
import io
import json
import math
from pathlib import Path
import statistics as st

DATA = Path(__file__).with_name("data")
TOPICS = {"review_indexing": "review", "open_access": "open_access"}
SCHEDULE = ((2019, 2020), (2021, 2022), (2023, 2024))
FINAL_YEAR = 2025
FEATURES = ("words", "colon", "question", "field")
BUDGET = 4
# A fixed baseline independent of language-model proposals.
FOUNDER = {"partitions": ["field", "words", "colon", "question"],
           "quantile": 0.5, "prior": 24, "risk": 0.0, "threshold": 0.0}


@dataclass(frozen=True)
class Article:
    id: str
    year: int
    field: str
    journal: str
    words: int
    question: int
    colon: int
    label: int


def load(topic: str, directory: Path = DATA):
    column = TOPICS[topic]
    raw = (directory / "records.csv").read_bytes()
    provenance = json.loads((directory / "provenance.json").read_text(encoding="utf-8"))
    if sha256(raw).hexdigest() != provenance["sha256"]:
        raise ValueError("Snapshot checksum mismatch")
    rows = [Article(r["id"], int(r["year"]), r["field"], r["journal"], int(r["words"]),
                    int(r["question"]), int(r["colon"]), int(r[column]))
            for r in csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))]
    if len({r.id for r in rows}) != len(rows) or any(
        r.label not in (0, 1) or r.question not in (0, 1) or r.colon not in (0, 1)
        or r.words < 1 or not r.id or not r.field or not r.journal for r in rows
    ):
        raise ValueError("Invalid or duplicate article metadata")
    if {r.year for r in rows} != set(range(2017, FINAL_YEAR + 1)):
        raise ValueError("Missing or unexpected study year")
    return rows, provenance


def policy(spec):
    if not isinstance(spec, dict) or set(spec) != set(FOUNDER):
        raise ValueError("Invalid policy fields")
    parts = spec["partitions"]
    if not isinstance(parts, list) or len(parts) != BUDGET:
        raise ValueError("Expected four partitions")
    clean = []
    for part in parts:
        if not isinstance(part, str) or len(part) > 64:
            raise ValueError("Invalid partition")
        keys = part.split("+")
        if len(keys) > 3 or len(set(keys)) != len(keys) or set(keys) - set(FEATURES):
            raise ValueError("Unsupported feature")
        clean.append("+".join(sorted(keys)))
    if len(set(clean)) != BUDGET:
        raise ValueError("Duplicate partition")
    for name, low, high in [("prior", 1, 300), ("quantile", 0.1, 0.9),
                            ("risk", 0, 3), ("threshold", 0, 2)]:
        value = spec[name]
        if type(value) not in (int, float) or not low <= value <= high:
            raise ValueError("Invalid policy parameter")
    return {**spec, "partitions": clean}


def profile(rows):
    """A compact view of training evidence. No titles or verbatim text in prompts."""
    def summary(group):
        return {"n": len(group), "positive": sum(r.label for r in group)}
    out = {"overall": summary(rows)}
    for key in ("year", "field", "colon", "question"):
        levels = sorted({getattr(r, key) for r in rows})
        out[key] = {str(k): summary([r for r in rows if getattr(r, key) == k]) for k in levels}
    mid = st.median(r.words for r in rows)
    out["title_word_median"] = mid
    out["longer_titles"] = summary([r for r in rows if r.words > mid])
    return out


def estimate(rows, reduction):
    """Article-weighted mean paired gain with a journal-clustered standard error."""
    if len(rows) != len(reduction) or not rows:
        raise ValueError("Missing paired losses")
    gain = st.fmean(reduction)
    residual = Counter()
    for r, x in zip(rows, reduction, strict=True):
        residual[r.journal] += x - gain
    k = len(residual)
    if k < 2:
        raise ValueError("Insufficient journal clusters")
    se = math.sqrt(k / (k - 1) * math.fsum(v * v for v in residual.values())) / len(rows)
    return {"gain": gain, "se": se, "n": len(rows), "journals": k}


def fit(rows, features, cutoff, prior):
    """Fit smoothed proportions without reading any calibration or evaluation labels."""
    freq, yes = Counter(), Counter()
    base = st.fmean(r.label for r in rows)
    keys = features.split("+") if features else []

    def key(r):
        return tuple(r.words > cutoff if name == "words" else getattr(r, name) for name in keys)

    for record in rows:
        group = key(record)
        freq[group] += 1
        yes[group] += record.label

    def predict(row):
        group = key(row)
        return (yes[group] + prior * base) / (freq[group] + prior)

    return predict


def squared(x):
    # Multiplication avoids platform-specific last-bit differences in libm pow.
    return x * x


def search(rows, year, spec):
    """Four probes with a common constant option. Score only on the calibration year."""
    spec = policy(spec)
    train = [r for r in rows if r.year < year - 1]
    calibration = [r for r in rows if r.year == year - 1]
    ordered = sorted(r.words for r in train)
    cutoff = ordered[round(spec["quantile"] * (len(ordered) - 1))]
    base = fit(train, "", cutoff, spec["prior"])
    trials = []
    winner, top, model = "constant", 0.0, base
    for features in spec["partitions"]:
        proposal = fit(train, features, cutoff, spec["prior"])
        fit_gain = estimate(calibration, [squared(base(r)-r.label) - squared(proposal(r)-r.label)
                                          for r in calibration])
        score = fit_gain["gain"] - spec["risk"] * fit_gain["se"]
        trials.append({"features": features, **fit_gain, "score": score})
        if score > top + 1e-12:
            winner, top, model = features, score, proposal
    trace = {"selected": winner, "cutoff": cutoff, "trials": trials,
             "train_n": len(train), "calibration_n": len(calibration)}
    return model, trace


def compare(rows, year, reference, candidate):
    # Both alternatives use the same fit and calibration sets; neither sees later data.
    old, old_trace = search(rows, year, reference)
    new, new_trace = search(rows, year, candidate)
    held = [r for r in rows if r.year == year]
    evidence = [{"id": r.id, "label": r.label, "reference": old(r), "candidate": new(r)}
                for r in held]
    first = [squared(v["reference"]-v["label"]) for v in evidence]
    second = [squared(v["candidate"]-v["label"]) for v in evidence]
    paired = estimate(held, [x-y for x, y in zip(first, second, strict=True)])
    summary = {**paired, "year": year, "reference_loss": st.fmean(first),
               "candidate_loss": st.fmean(second), "reference_search": old_trace,
               "candidate_search": new_trace}
    return summary, evidence


def decide(gate, audit, threshold):
    """Require a positive audited gain to keep a provisional update."""
    if gate["gain"] <= max(1e-12, threshold * gate["se"]):
        return "reject"
    if audit["gain"] <= 1e-12:
        return "reverse"
    return "accept"


def evaluate(rows, history, spec):
    """Evaluate both policies within each year, recalibrating before each new cohort."""
    parent = history[-1]["active"] if history else FOUNDER
    spec = policy(spec)
    if spec == policy(parent):
        raise ValueError("Unchanged policy")
    gate_year, audit_year = SCHEDULE[len(history)]
    gate, gate_predictions = compare(rows, gate_year, parent, spec)
    audit, audit_predictions = compare(rows, audit_year, parent, spec)
    # A proposed policy cannot lower the threshold governing its own admission.
    action = decide(gate, audit, parent["threshold"])
    return {"generation": len(history) + 1, "gate": gate, "audit": audit,
            "decision": action, "parent": parent, "proposed": spec,
            "active": spec if action == "accept" else parent}, {
                "gate": gate_predictions, "audit": audit_predictions}


def challenge(rows, history):
    """Score every locked checkpoint at the same starting point; never feed this back."""
    if len(history) != len(SCHEDULE):
        raise ValueError("Complete every generation before final scoring")
    results = []
    evidence = {}
    for i, spec in enumerate([FOUNDER] + [r["active"] for r in history]):
        result, pairs = compare(rows, FINAL_YEAR, FOUNDER, spec)
        results.append({"checkpoint": i, **result})
        evidence[f"G{i}"] = pairs
    return results, evidence
