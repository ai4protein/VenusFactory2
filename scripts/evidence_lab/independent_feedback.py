"""Read-only replay of a locked feedback study using standard-library arithmetic.

Run with python -B -m scripts.evidence_lab.independent_feedback. Add --original
to verify the separate 28-call follow-up on the original 2025 sample. The verifier
never imports the production study runner or evaluator and cannot submit jobs.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime
from fractions import Fraction
from functools import lru_cache
from hashlib import sha256
from itertools import product
import io
import json
import math
from pathlib import Path
import re
from statistics import median

if __package__:
    from . import crosscheck as exact
else:
    import crosscheck as exact

BASE = exact.ROOT / "docs/rsi/feedback-study"
LAB = exact.ROOT / "src/agent/scientist/evidence_lab"
CODE = [LAB / name for name in ("feedback.py", "engine.py", "prompts.py")]
CODE.append(LAB.parent / "literature_fallback/desktop.py")
FLAGS = {"references": "hasReferences", "supplement": "hasSuppl"}
ARMS = ("visible", "masked")
YEARS = [(year, year + 1) for year in range(2017, 2024, 2)]
MODEL = "gpt-6.3-astra"
TOL = 1e-12
PREFIX_SHA = "0fe2351be29660085f6c7636090a6f145ea3faf5fcabb1d0ccaed0d4715022e1"
ORIGINAL_PREFIX_SHA = "15ec9295f32795f7e8d7262a58de19017b68b5e0d109e483196d12051e622381"
METRICS = ("gate_gain", "audit_gain", "gate_z", "audit_z", "next_gain", "proposal_gain", "active_gain")
check = exact.check


def sha(raw):
    return sha256(raw).hexdigest()


def unique(pairs):
    obj = dict(pairs)
    check(len(obj) == len(pairs), "Duplicate JSON key")
    return obj


def loads(raw):
    return json.loads(raw, object_pairs_hook=unique)


def schedule(*, original=False):
    draws = (1,) if original else (1, 2)
    for g in range(1, 5):
        for i, (panel, endpoint, draw) in enumerate(product("AB", FLAGS, draws)):
            # The follow-up balances submission order by task rather than draw.
            visible_first = (i + g) % 2 == 0 if original else (draw + g) % 2 == 1
            arms = ("shared",) if g == 1 else (ARMS if visible_first else ARMS[::-1])
            for arm in arms:
                name = f"{panel}-{endpoint}-{draw}-{g}-{arm}"
                yield name, panel, endpoint, draw, g, arm


def locked_inputs(base, *, original=False):
    """Check the complete lock and all receipt hashes before reading any outcomes."""
    lock_path = base / "locked.json"
    check(lock_path.is_file(), "Experiment not locked. No study data were opened.")
    lock = loads(lock_path.read_bytes())
    plan_bytes = (base / "dispatch.json").read_bytes()
    check(lock["plan"] == sha(plan_bytes), "Dispatch digest mismatch")
    plan = loads(plan_bytes)
    names = [s[0] for s in schedule(original=original)]
    check(plan["order"] == names and set(lock["attempts"]) == set(names), "Slot assignment mismatch")
    check(plan["schedule"] == [list(x) for x in YEARS] and plan["probes"] == 4, "Budget or schedule")
    check((plan["requested"], plan["effort"], plan["timeout"]) == (MODEL, "ultra", 360), "Model profile")
    files = base / "calls"
    check({p.stem for p in files.glob("*.json")} == set(names) and not any(files.glob("*.pending")),
          "Unexpected, missing or pending request")
    calls = {}
    for name in names:
        raw = (files / f"{name}.json").read_bytes()
        check(sha(raw) == lock["attempts"][name], f"{name}: receipt digest mismatch")
        row = loads(raw)
        check(row["id"] == name and row["requested"] == MODEL and row["effort"] == "ultra",
              f"{name}: receipt identity")
        check(row["prompt_sha256"] == sha(row["prompt"].encode()), f"{name}: prompt digest")
        if isinstance(row.get("raw"), str):
            check(row.get("answer_sha256") == sha(row["raw"].encode()), f"{name}: answer digest")
        check(datetime.fromisoformat(row["finished"]) >= datetime.fromisoformat(row["started"]),
              f"{name}: inverted timestamps")
        for k in ("input_tokens", "output_tokens", "total_tokens", "cached_input_tokens", "reasoning_output_tokens"):
            val = row.get(k)
            check(val is None or type(val) is int and val >= 0, f"{name}: invalid {k}")
        if row.get("total_tokens") is not None:
            check(row.get("input_tokens") is not None and row.get("output_tokens") is not None and
                  row["input_tokens"] + row["output_tokens"] == row["total_tokens"], f"{name}: token mismatch")
        calls[name] = row
    source = base.parent if original else base
    paths = CODE + [base / "PROTOCOL.md", source / "records.csv", source / "provenance.json"]
    if original:
        paths.extend(Path(__file__).with_name(name) for name in ("original.py", "run_feedback.py"))
    inputs = {p.name: p.read_bytes().replace(b"\r\n", b"\n") for p in paths}
    check(plan["inputs"] == {name: sha(raw) for name, raw in inputs.items()}, "Locked input mismatch")
    return calls, inputs


def articles(inputs):
    meta = loads(inputs["provenance.json"])
    raw = inputs["records.csv"]
    check(meta["sha256"] == sha(raw), "Provenance digest mismatch")
    panels = {"A": [], "B": []}
    ids = set()
    for row in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
        check(row["id"] and row["id"] not in ids and row["journal"], "Invalid or repeated article")
        ids.add(row["id"])
        for name in ("year", "words", "colon", "question", *FLAGS):
            row[name] = int(row[name])
        check(row["words"] > 0 and all(row[k] in {0, 1} for k in ("question", "colon", *FLAGS)),
              "Invalid article features or flag")
        panels[row["panel"]].append(row)
    for key, rows in panels.items():
        groups = set(meta["panels"][key])
        counts = Counter((r["field"], r["year"]) for r in rows)
        check(len(groups) == 3 and counts == dict.fromkeys(product(groups, range(2015, 2026)), 100),
              f"Incomplete panel {key}")
    return panels


def decode(row):
    """Parse a proposal before comparing it with the path's earlier proposals."""
    if row.get("error"):
        return None, None, row["error"]
    try:
        raw = row.get("raw")
        check(type(raw) is str and len(raw) <= 8000, "Length")
        answer = loads(raw)
        check(type(answer) is dict and set(answer) == {"hypothesis", "rationale", "falsifier", "program"}, "Keys")
        for k, v in answer.items():
            check(type(v) is str and v.strip() and len(v) <= 1400, "Field")
            if k != "program":
                check(not re.search(r"https?://|www[.]|[<>\x00-\x08]", v, re.I), "Markup")
        spec = loads(answer["program"])
        check(type(spec) is dict and set(spec) == set(exact.START), "Policy")
        limits = {"risk": (0, 3), "threshold": (0, 2), "prior": (1, 300), "quantile": (0.1, 0.9)}
        for k, (low, high) in limits.items():
            check(type(spec[k]) in (float, int) and low <= spec[k] <= high, k)
        parts = spec["partitions"]
        check(type(parts) is list and len(parts) == 4, "Budget")
        clean = []
        for part in parts:
            check(type(part) is str and len(part) <= 64, "Partition")
            keys = part.split("+")
            check(len(set(keys)) == len(keys) <= 3 and set(keys) <= set(exact.START["partitions"]), "Feature")
            clean.append("+".join(sorted(keys)))
        check(len(set(clean)) == 4, "Duplicate partition")
        spec["partitions"] = clean
        return spec, " ".join(answer["hypothesis"].split()), None
    except (ValueError, KeyError, TypeError, RecursionError):
        return None, None, "invalid_response"


def profile(rows, endpoint):
    def summarize(group):
        return {"n": len(group), "positive": sum(r[endpoint] for r in group)}
    result = {"overall": summarize(rows)}
    for name in ("year", "field", "question", "colon"):
        groups = defaultdict(list)
        for r in rows:
            groups[r[name]].append(r)
        result[name] = {str(k): summarize(group) for k, group in groups.items()}
    middle = median(r["words"] for r in rows)
    result["title_word_median"] = middle
    result["longer_titles"] = summarize([r for r in rows if r["words"] > middle])
    return result


def compare(want, got, name):
    if isinstance(want, dict):
        check(type(got) is dict and set(want) == set(got), f"{name}: unexpected fields")
        return max((compare(v, got[k], name + "/" + k) for k, v in want.items()), default=0)
    if isinstance(want, list):
        check(type(got) is list and len(want) == len(got), f"{name}: unexpected list")
        return max((compare(x, y, name) for x, y in zip(want, got)), default=0)
    if type(want) in (float, int):
        check(type(got) in (int, float), f"{name}: expected number")
        error = abs(want - got)
        check(error <= TOL, f"{name}: numeric mismatch")
        return error
    check(want == got, f"{name}: value mismatch")
    return 0


def check_prompt(name, receipt, expected, *, original=False):
    prefix, delimiter, data = receipt["prompt"].partition("\nEvidence:\n")
    digest = ORIGINAL_PREFIX_SHA if original else PREFIX_SHA
    check(delimiter and sha((prefix + delimiter).encode()) == digest, f"{name}: instruction prefix")
    return compare(expected, loads(data), name + "/evidence")


def scorer(panels):
    """Memoize the rational replay by panel, endpoint, evaluation year and policy."""
    @lru_cache(maxsize=None)
    def fit(panel, endpoint, year, spec):
        return exact.search(panels[panel], endpoint, year, loads(spec))

    def score(panel, endpoint, year, ref, candidate):
        first, second = (fit(panel, endpoint, year, json.dumps(p, sort_keys=True)) for p in (ref, candidate))
        held = [r for r in panels[panel] if r["year"] == year]
        point = exact.paired(held, first.losses, second.losses)
        journals = defaultdict(Fraction)
        sizes = Counter()
        for row in held:
            uid, key = row["id"], row["journal"]
            journals[key] += first.losses[uid] - second.losses[uid]
            sizes[key] += 1
        total = sum(journals.values())
        minimum = min((total - amount) / (len(held) - sizes[key]) for key, amount in journals.items())
        return dict(gain=point["gain"], se=point["se"], worst_drop=float(minimum),
                    previous=first.trace["selected"], selected=second.trace["selected"])
    return score


def limits(trials, active):
    eligible = [r for r in trials if r["decision"] != "failed" and r["gate"]["gain"] > TOL]
    misses = sum(r["audit"]["gain"] <= TOL for r in eligible)
    audit_z = 2 * (1 + misses) / (2 + len(eligible))
    return max(active["threshold"], audit_z - 1), audit_z


def decide(error, gate, audit, gate_z, audit_z, *, original=False):
    if error:
        return "failed", error
    if gate["gain"] <= TOL:
        return "reject", "gate_no_gain"
    if gate["gain"] <= gate_z * gate["se"]:
        return "reject", "gate_uncertain"
    if audit["gain"] <= TOL:
        return "rollback", "audit_no_gain"
    if original:
        # Journal sensitivity was descriptive only under this admission rule.
        return "accept", "replicated"
    if audit["worst_drop"] <= TOL:
        return "rollback", "journal_sensitive"
    if audit["gain"] <= audit_z * audit["se"]:
        return "rollback", "audit_uncertain"
    return "accept", "replicated"


def replay(panels, calls, *, original=False):
    measure = scorer(panels)
    paths = {}
    expected = {}
    prompt_error = 0
    for name, panel, endpoint, draw, g, arm in schedule(original=original):
        key = (panel, endpoint, draw)
        parent, trials = paths.get((key, arm), (exact.START, []))
        gate_year, audit_year = YEARS[g - 1]
        evidence = {"catalog_flag": FLAGS[endpoint], "generation": g, "active_policy": parent,
                    "profile": profile([r for r in panels[panel] if r["year"] < gate_year], endpoint),
                    "trials": trials if arm == "visible" else []}
        prompt_error = max(prompt_error, check_prompt(name, calls[name], evidence, original=original))
        spec, hypothesis, error = decode(calls[name])
        if spec and spec in [exact.START, *(r["proposed"] for r in trials)]:
            error = "repeated_policy"
        candidate = parent if error else spec
        gate_z, audit_z = (parent["threshold"], 0.0) if original else limits(trials, parent)
        gate = measure(panel, endpoint, gate_year, parent, candidate)
        audit = measure(panel, endpoint, audit_year, parent, candidate)
        decision, reason = decide(error, gate, audit, gate_z, audit_z, original=original)
        active = candidate if decision == "accept" else parent
        trial = dict(generation=g, hypothesis=hypothesis, proposed=spec, gate=gate, audit=audit,
                     decision=decision, reason=reason)
        for branch in (ARMS if g == 1 else (arm,)):
            paths[key, branch] = active, [*trials, trial]
        expected[name] = dict(decision=decision, reason=reason, gate_gain=gate["gain"], audit_gain=audit["gain"],
                              gate_z=gate_z, audit_z=audit_z,
                              next_gain=measure(panel, endpoint, audit_year + 1, parent, candidate)["gain"],
                              proposal_gain=measure(panel, endpoint, 2025, parent, candidate)["gain"],
                              active_gain=measure(panel, endpoint, 2025, exact.START, active)["gain"])
    return expected, prompt_error


def check_table(path, expected):
    errors = dict.fromkeys(METRICS, 0)
    seen = set()
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        headers = reader.fieldnames or []
        check(len(headers) == len(set(headers)) and {"slot", "decision", "reason", *METRICS} <= set(headers),
              "Missing or duplicate decision columns")
        for row in reader:
            name = row["slot"]
            check(name in expected and name not in seen, f"Unexpected or duplicate slot {name}")
            seen.add(name)
            for field in ("decision", "reason"):
                compare(expected[name][field], row[field], name + "/" + field)
            for metric in METRICS:
                err = compare(expected[name][metric], float(row[metric]), name + "/" + metric)
                errors[metric] = max(errors[metric], err)
    check(seen == set(expected), "Missing decision rows")
    return errors


def audit(base=BASE, *, original=False):
    base = Path(base)
    if original and base == BASE:
        base = BASE / "original"
    calls, inputs = locked_inputs(base, original=original)
    expected, prompt_error = replay(articles(inputs), calls, original=original)
    errors = check_table(base / "decisions.csv", expected)
    return {"slots": len(expected), "decisions": dict(Counter(x["decision"] for x in expected.values())),
            "known_tokens": sum(r.get("total_tokens") or 0 for r in calls.values()),
            "unknown_usage": sum(r.get("total_tokens") is None for r in calls.values()),
            "max_prompt_abs_error": prompt_error, "max_abs_error_by_metric": errors,
            "max_abs_error": max(prompt_error, *errors.values())}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=BASE)
    parser.add_argument("--original", action="store_true", help="Verify the exploratory 28-call follow-up")
    args = parser.parse_args()
    print(json.dumps(audit(args.directory, original=args.original), sort_keys=True, indent=2))
