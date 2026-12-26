"""Offline audit of the locked primary decision study, excluding transfer.

This verifier has no model client. It replays retained responses using the
independent rational search implementation, then checks the published tables.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime
from fractions import Fraction
from functools import lru_cache
from itertools import product
import io
import json
import math
from pathlib import Path

if __package__:
    from . import independent_feedback as prior
else:
    import independent_feedback as prior

exact = prior.exact
check, loads, sha, TOL = exact.check, prior.loads, prior.sha, prior.TOL
BASE = exact.ROOT / "docs/rsi/decision-study"
YEARS = [(y, y + 1, y + 2) for y in (2013, 2016, 2019, 2022)]
ARMS = ("learning", "frozen")
COUNTERS = ("input_tokens", "output_tokens", "total_tokens", "cached_input_tokens", "reasoning_output_tokens")


def receipt(name, row):
    check(row["id"] == name and row["requested"] == prior.MODEL and row["effort"] == "ultra",
          f"{name}: model profile or request identity")
    check(row["prompt_sha256"] == sha(row["prompt"].encode()), f"{name}: request digest")
    if isinstance(row.get("raw"), str):
        check(row["answer_sha256"] == sha(row["raw"].encode()), f"{name}: response digest")
    check(datetime.fromisoformat(row["finished"]) >= datetime.fromisoformat(row["started"]),
          f"{name}: call timing")
    for metric in COUNTERS:
        v = row.get(metric)
        check(v is None or type(v) is int and v >= 0, f"{name}: invalid {metric}")
    if row.get("total_tokens") is not None:
        check(row.get("input_tokens") is not None and row.get("output_tokens") is not None and
              row["total_tokens"] == row["input_tokens"] + row["output_tokens"], f"{name}: token sum")


def score_pair(rows, first, second):
    """All differences are paired by article ID before estimating journal uncertainty."""
    deltas = {r["id"]: first.losses[r["id"]] - second.losses[r["id"]] for r in rows}
    groups, sizes = defaultdict(Fraction), Counter()
    for row in rows:
        groups[row["journal"]] += deltas[row["id"]]
        sizes[row["journal"]] += 1
    total = sum(groups.values())
    omitted = [(total - value) / (len(rows) - sizes[key]) for key, value in groups.items()]
    stats = exact.paired(rows, first.losses, second.losses)
    stats.update(previous=first.trace["selected"], selected=second.trace["selected"],
                 worst_drop=float(min(omitted)), fragile_clusters=sum(v <= TOL for v in omitted),
                 reference_loss=exact.mean_loss(rows, first), candidate_loss=exact.mean_loss(rows, second))
    return stats


class Replay:
    def __init__(self, panels):
        self.panels = panels
        self.fit = lru_cache(maxsize=None)(self._fit)

    def _fit(self, panel, target, year, spec):
        return exact.search(self.panels[panel], target, year, loads(spec))

    def losses(self, task, policy):
        return self.fit(*task[:2], 2025, json.dumps(policy, sort_keys=True)).losses

    def compare(self, task, year, parent, proposed):
        panel, target = task[:2]
        a, b = (self.fit(panel, target, year, json.dumps(p, sort_keys=True)) for p in (parent, proposed))
        return score_pair([r for r in self.panels[panel] if r["year"] == year], a, b)


FLAGS = {"pdf": "hasPDF equals Y", "cited": "citedByCount is at least five"}
FOCUS = {1: "Consider the stability of small strata.",
         2: "Consider the tradeoff between interactions and complexity.",
         3: "Consider how variation across publication years might affect calibration."}
PREFIX = "aa7889a01762ed5c68d3f68ea07dc99fa1cb0735ac9a756038839e577c163167"
CODE = [*prior.CODE, prior.LAB / "credit.py",
        Path(__file__).with_name("run_feedback.py"), Path(__file__).with_name("decisions.py")]


def schedule():
    for g in range(1, 5):
        for n, (panel, endpoint, draw) in enumerate(product("AB", FLAGS, (1, 2, 3))):
            order = ARMS if (n + g) % 2 else ARMS[::-1]
            for arm in (("shared",) if g == 1 else order):
                yield f"{panel}-{endpoint}-{draw}-{g}-{arm}"


def locked_inputs(base):
    """Do not open records or outcome tables until all primary calls are sealed."""
    path = base / "locked.json"
    check(path.is_file(), "Primary experiment not locked")
    lock = loads(path.read_bytes())
    raw = (base / "dispatch.json").read_bytes()
    check(lock["plan"] == sha(raw), "Dispatch digest mismatch")
    plan = loads(raw)
    names = list(schedule())
    check(len(set(names)) == 84 and names == plan["order"] and set(names) == set(lock["attempts"]),
          "Incomplete or altered dispatch")
    check(plan["schedule"] == list(map(list, YEARS)) and plan["probes"] == 4, "Incorrect trial design")
    check((plan["requested"], plan["effort"], plan["timeout"]) == (prior.MODEL, "ultra", 360),
          "Unexpected model budget")
    folder = base / "calls"
    check({r.stem for r in folder.glob("*.json")} == set(names) and not any(folder.glob("*.pending")),
          "Missing, pending or additional requests")
    calls = {}
    for name in names:
        raw = (folder / (name + ".json")).read_bytes()
        check(sha(raw) == lock["attempts"][name], f"{name}: receipt digest mismatch")
        calls[name] = loads(raw)
        receipt(name, calls[name])
    paths = CODE + [base / key for key in ("PROTOCOL.md", "records.csv", "provenance.json")]
    inputs = {p.name: p.read_bytes().replace(b"\r\n", b"\n") for p in paths}
    check(plan["inputs"] == {name: sha(content) for name, content in inputs.items()}, "Input drift")
    return calls, inputs


def check_history(row, task, g, active, past, sample):
    """Compare recorded evidence with pre-gate summaries and matured feedback only."""
    header, split, payload = row["prompt"].partition("\nEvidence:\n")
    check(split and sha((header + split).encode()) == PREFIX, f"{row['id']}: changed instructions")
    _, endpoint, draw = task
    pre_gate = [r for r in sample if r["year"] < YEARS[g - 1][0]]
    expected = dict(flag_at_retrieval=FLAGS[endpoint], generation=g, emphasis=FOCUS[draw],
                    active=active, past_trials=past, summary=prior.profile(pre_gate, endpoint))
    return prior.compare(expected, loads(payload), row["id"] + "/evidence")


def usage(calls):
    output = {}
    for arm in ("shared", *ARMS, "all"):
        group = [row for name, row in calls.items() if arm == "all" or name.endswith("-" + arm)]
        known = [row["total_tokens"] for row in group if row.get("total_tokens") is not None]
        output[arm] = {"calls": len(group), "known_tokens": sum(known) if known else None,
                       "unknown_usage": len(group) - len(known)}
    return output


def heldout_effects(scores, data):
    """Evaluate mean frozen loss minus learning loss, conditional on the paired paths."""
    held = [r for rows in data.values() for r in rows if r["year"] == 2025]
    means = {}
    for g in range(1, 5):
        values = defaultdict(list)
        for task in product("AB", FLAGS, (1, 2, 3)):
            frozen, learning = (scores[task, arm, g] for arm in ("frozen", "learning"))
            for uid in frozen:
                values[uid].append(frozen[uid] - learning[uid])
        check(set(values) == {r["id"] for r in held} and {len(v) for v in values.values()} == {6},
              "Unbalanced final outcomes")
        means[g] = {uid: sum(v) / len(v) for uid, v in values.items()}
    comparisons = {f"G{g}": exact.paired(held, v, defaultdict(Fraction)) for g, v in means.items()}
    comparisons["G4-G2"] = exact.paired(held, means[4], means[2])
    return comparisons



def initial():
    return {"gate": [0.0] * 3, "audit": [0.0] * 3}


def signal(result):
    gain, se = result["gain"], result["se"]
    check(math.isfinite(gain) and math.isfinite(se) and se >= 0, "Invalid paired gain or SE")
    if abs(gain) <= TOL:
        return 0.0
    return gain / (abs(gain) + se + TOL)


def clip(x):
    check(math.isfinite(x), "Invalid policy state")
    return min(0.35, max(-0.35, x))


def index(result):
    return 1 if result["previous"] == result["selected"] else 2


def decide(state, parent, gate, audit):
    def adjusted(stage, result):
        offsets = state[stage]
        return signal(result) + clip(offsets[0] + offsets[index(result)])

    threshold = parent["threshold"]
    if adjusted("gate", gate) <= threshold / (1 + threshold):
        return "reject"
    if adjusted("audit", audit) <= 0 or (gate["gain"] <= TOL and audit["gain"] <= TOL):
        return "rollback"
    return "accept"


def classify(action, delayed):
    if action == "failed":
        return "failed"
    if abs(delayed["gain"]) <= TOL:
        return "tie"
    if (action == "accept") == (delayed["gain"] > 0):
        return "correct"
    return "false_" + action


def advance(state, trials, before):
    """One simultaneous batch per draw. Only observed, valid decisions enter the divisor."""
    valid = [t for t in trials if t["decision"] != "failed"]
    if not valid:
        return {k: v[:] for k, v in state.items()}
    updates = defaultdict(list)
    for trial in valid:
        check(trial["gate"]["year"] < trial["audit"]["year"] < trial["feedback"]["year"] < before,
              "Premature feedback")
        label = classify(trial["decision"], trial["feedback"])
        # Weight is 1/4 per pair of offsets, split equally across both stages on a false acceptance.
        weights = {"false_reject": {"gate": 0.25}, "false_rollback": {"audit": 0.25},
                   "false_accept": {"gate": 0.125, "audit": 0.125}}.get(label, {})
        for stage, weight in weights.items():
            increment = weight * signal(trial["feedback"])
            updates[stage, 0].append(increment)
            updates[stage, index(trial[stage])].append(increment)
    return {stage: [clip(value + math.fsum(updates[stage, k]) / len(valid))
                    for k, value in enumerate(offsets)] for stage, offsets in state.items()}


def panels(inputs):
    raw, meta = inputs["records.csv"], loads(inputs["provenance.json"])
    check(sha(raw) == meta["sha256"], "Provenance mismatch")
    ids, groups = set(), {"A": [], "B": []}
    check(set(meta["panels"]) == set(groups) and len(set(meta["panels"]["A"] + meta["panels"]["B"])) == 6,
          "Unexpected panel definitions")
    for row in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
        check(row["id"] and row["id"] not in ids and row["journal"], "Repeated or missing identity")
        ids.add(row["id"])
        for key in ("year", "words", "question", "colon", "pdf", "cited"):
            row[key] = int(row[key])
        check(row["words"] > 0 and all(row[k] in (0, 1) for k in ("question", "colon", "pdf", "cited")),
              "Invalid features or labels")
        check(row["panel"] in groups, "Not a primary panel")
        groups[row["panel"]].append(row)
    for label, sample in groups.items():
        fields = set(meta["panels"][label])
        expected = dict.fromkeys(product(range(2011, 2026), fields), 100)
        actual = Counter((r["year"], r["field"]) for r in sample)
        check(len(fields) == 3 and actual == expected, f"Incomplete panel {label}")
    check(meta["rows"] == len(ids) == 9000, "Primary sample size")
    return groups


def replay(calls, data):
    """Advance each draw from a single starting state per arm and generation."""
    numerics = Replay(data)
    score = numerics.compare
    expected, paths, scores = {}, {}, {}
    prompt_error = 0
    for draw in (1, 2, 3):
        state = initial()
        for g, (gate, audit, delayed) in enumerate(YEARS, 1):
            for arm in (("shared",) if g == 1 else ARMS):
                before = initial() if arm == "frozen" else state
                batch = {}
                for panel, endpoint in product("AB", ("pdf", "cited")):
                    task = panel, endpoint, draw
                    name = f"{panel}-{endpoint}-{draw}-{g}-{arm}"
                    parent, past = paths.get((task, arm), (exact.START, []))
                    err = check_history(calls[name], task, g, parent, past, data[panel])
                    prompt_error = max(prompt_error, err)
                    proposed, hypothesis, error = prior.decode(calls[name])
                    if proposed is not None and proposed in [exact.START, *(r["proposed"] for r in past)]:
                        error = "repeated_policy"
                    alt = parent if error else proposed
                    effects = {stage: {**score(task, year, parent, alt), "year": year}
                               for stage, year in zip(("gate", "audit", "feedback"), (gate, audit, delayed))}
                    choice = "failed" if error else decide(before, parent, effects["gate"], effects["audit"])
                    active = alt if choice == "accept" else parent
                    batch[name] = dict(decision=choice, **effects)
                    expected[name] = dict(decision=choice, reason=error or choice,
                                          mistake=classify(choice, effects["feedback"]),
                                          gate_gain=effects["gate"]["gain"], audit_gain=effects["audit"]["gain"],
                                          feedback_gain=effects["feedback"]["gain"], state_before=before,
                                          active_gain=score(task, 2025, exact.START, active)["gain"],
                                          proposal_gain=score(task, 2025, parent, alt)["gain"])
                    feedback = {k: v for k, v in effects["feedback"].items()
                                if k not in {"reference_loss", "candidate_loss"}}
                    record = dict(hypothesis=hypothesis, proposed=proposed, decision=choice,
                                  mistake=expected[name]["mistake"], feedback=feedback)
                    for branch in (ARMS if g == 1 else (arm,)):
                        paths[task, branch] = active, [*past, record]
                        scores[task, branch, g] = numerics.losses(task, active)
                if arm != "frozen":
                    state = advance(before, batch.values(), delayed + 1)
                for name in batch:
                    expected[name]["state_after"] = state if arm != "frozen" else initial()
    return expected, heldout_effects(scores, data), prompt_error


def check_table(path, expected):
    errors, seen = Counter(), set()
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        keys = set(next(iter(expected.values()))) | {"slot"}
        headers = reader.fieldnames or []
        check(len(set(headers)) == len(headers) and keys <= set(headers), "Missing or duplicate decision columns")
        for row in reader:
            name = row["slot"]
            check(name in expected and name not in seen, f"Unexpected or repeated slot {name}")
            seen.add(name)
            for key, value in expected[name].items():
                actual = row[key]
                if key.startswith("state_"):
                    actual = loads(actual)
                elif key.endswith("_gain"):
                    actual = float(actual)
                error = prior.compare(value, actual, f"{name}/{key}")
                errors[key] = max(errors[key], error)
    check(seen == set(expected), "Decision slots are missing")
    return dict(errors)



def audit(base=BASE):
    base = Path(base)
    calls, inputs = locked_inputs(base)
    expected, effects, prompt_error = replay(calls, panels(inputs))
    errors = check_table(base / "decisions.csv", expected)
    return {"slots": len(expected), "usage": usage(calls),
            "decisions": dict(Counter(x["decision"] for x in expected.values())),
            "feedback": dict(Counter(x["mistake"] for x in expected.values())),
            "max_abs_error": max(prompt_error, *errors.values()), "prompt_error": prompt_error,
            "table_errors": errors, "frozen_minus_learning_2025": effects}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=BASE)
    print(json.dumps(audit(parser.parse_args().directory), indent=2, sort_keys=True, allow_nan=False))
