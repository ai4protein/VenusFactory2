"""Descriptive audit of frozen development records. No external outcomes."""
from collections import Counter, defaultdict
from datetime import datetime
from fractions import Fraction
from hashlib import sha256
import json
from math import isclose, sqrt
from pathlib import Path
from statistics import variance


ROOT = Path(__file__).resolve().parents[1]
ARMS = ("learn", "reset", "fixed", "state")
CHAINS = range(1, 7)
N = len(CHAINS)
CRITICAL = 6.13836972712
USAGE = ("input_tokens", "output_tokens", "total_tokens",
         "cached_input_tokens", "reasoning_output_tokens")


def check(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    check(path.is_file() and not path.is_symlink(), "Missing or indirect development input")
    return json.loads(path.read_bytes())


def digest(text):
    return sha256(text.encode("utf-8")).hexdigest()


def verdict(judge, gains):
    a, b, _ = gains
    gate, weight, cutoff = judge
    if a <= gate:
        return "reject"
    return "accept" if weight*a+(100-weight)*b > 100*cutoff else "rollback"


def error(action, c):
    if (action == "accept" and c < 0) or (action in ("reject", "rollback") and c > 0):
        return "false_"+action
    return None


def tally(rows):
    tokens = {}
    for field in USAGE:
        values = [r[field] for r in rows if r.get(field) is not None]
        tokens[field] = dict(known_sum=sum(values) if values else None, missing=len(rows)-len(values))
    return dict(attempts=len(rows), failures=sum(bool(r.get("error")) for r in rows), tokens=tokens)


def receipts(paths, ledger, development):
    directory = ROOT/"calls"
    check(directory.is_dir() and not directory.is_symlink(), "Missing calls directory")
    records = {p.stem: read(p) for p in sorted(directory.glob("*.json"))}
    links = defaultdict(list)
    for key, path in paths.items():
        index, arm = key.split("-")
        check(len(path) == 5, "Expected five actions per path")
        for i, event in enumerate(path):
            slot = event["slot"]
            links[slot].append(arm)
            row = records[slot]
            state = json.loads(row["prompt"].splitlines()[-1])
            feedback = [] if arm == "state" else [
                {k: e[k] for k in ("action", "gains", "cells")} for e in path[:i]]
            check(slot.startswith(f"g{i+1}-c{index}-") and state["path"] == int(index)
                  and state["generation"] == i+1 and state["parent"] == event["before"]
                  and state["feedback"] == feedback, "Prompt context mismatch")
            check(event["error"] == row.get("error"), "Delivery mismatch")
            if event["error"]:
                check(event["proposed"] is None, "Failed offer replaced")
            else:
                check(json.loads(json.loads(row["raw"])["program"]) == event["proposed"],
                      "Different delivered offer")
    check(records.keys() == ledger.keys() == links.keys()
          and len({r["prompt"] for r in records.values()}) == len(records), "Receipt coverage")
    for slot, row in records.items():
        check(row["id"] == slot and row["prompt_sha256"] == digest(row["prompt"])
              and all(row.get(k) == v for k, v in ledger[slot].items()), "Receipt discrepancy")
        if isinstance(row.get("raw"), str):
            check(row["answer_sha256"] == digest(row["raw"]), "Answer digest")
        if row.get("total_tokens") is not None:
            check(row["total_tokens"] == row["input_tokens"]+row["output_tokens"], "Token sum")
    physical = list(records.values())
    logical = [records[k] for k, arms in links.items() for _ in arms]
    rounds = [[r for slot, r in records.items() if slot.startswith(f"g{g}-")] for g in range(1, 6)]
    for early, late in zip(rounds, rounds[1:]):
        check(max(datetime.fromisoformat(r["finished"]) for r in early)
              <= min(datetime.fromisoformat(r["started"]) for r in late), "Overlapping rounds")
    summary = dict(physical=tally(physical), logical=tally(logical), by_generation=list(map(tally, rounds)))
    check(summary == development["usage"], "Reported usage disagrees with physical receipts")
    summary["missing_fields"] = {k: sum(r.get(k) is None for r in physical)
                                 for k in ("actual_model", "cost_usd")}
    summary["failure_types"] = dict(Counter(r["error"] for r in physical if r.get("error")))
    summary["shared_failures"] = {k: sorted(v) for k, v in links.items()
                                  if len(v) > 1 and records[k].get("error")}
    summary["learn_reset_shared_by_generation"] = [
        sum(paths[f"{c}-learn"][g]["slot"] == paths[f"{c}-reset"][g]["slot"] for c in CHAINS)
        for g in range(5)]
    summary["late_physical"] = {}
    for visible in (True, False):
        subset = [r for group in rounds[2:] for r in group
                  if bool(json.loads(r["prompt"].splitlines()[-1])["feedback"]) == visible]
        summary["late_physical"]["feedback" if visible else "no_feedback"] = tally(subset)
    return summary


def exposure(paths, development, plan):
    report = {}
    all_offers = set()
    for arm in ARMS:
        decisions, errors = [], []
        counts = Counter()
        for c in CHAINS:
            key = f"{c}-{arm}"
            path = paths[key]
            initial = path[0]["retained"]["judge"]
            for i, event in enumerate(path):
                g = i+1
                action, actual = event["action"], event["before"]["judge"]
                if i:
                    parent = path[0 if arm == "reset" else i-1]["retained"]
                    check(event["before"] == parent, "Incorrect incumbent")
                check(event["gains"] == [round(Fraction(d, 2*1152)) for d in event["deltas"]],
                      "Gains not rounded once")
                expected = "failed" if event["error"] else (
                    "initialize" if not i else verdict(actual, event["gains"]))
                check(action == expected, "Action mismatch")
                retained = event["proposed"] if action in ("accept", "initialize") else event["before"]
                if arm == "fixed":
                    retained = dict(retained, judge=[0, 50, 0])
                check(event["retained"] == retained
                      and plan["unmasked"][key][g]["judge"] == retained["judge"],
                      "Unexpected retained judge")
                counts[action] += 1
                if not i or event["error"]:
                    continue
                all_offers.add(event["slot"])
                decisions.append(dict(path=c, generation=g, slot=event["slot"], judge=actual,
                                      g1_judge=initial, action=action, different_judge=actual != initial,
                                      g1_action=verdict(initial, event["gains"])))
                kind = error(action, event["gains"][2])
                check(kind == development["decisions"][key][i]["selection_error"], "Error mismatch")
                if kind is None:
                    continue
                # The judge retained at Gg was proposed before its own C was known.
                # Track later adoption and actual use, including delayed delivery.
                later = path[g:]
                origin, adopted, used = None, [], []
                for j, next_event in enumerate(later, g+1):
                    if origin is not None and next_event["error"] is None:
                        used.append([origin, j])
                    old = next_event["before"]["judge"]
                    new = next_event["retained"]["judge"]
                    if (arm == "learn" and next_event["action"] == "accept" and new != old):
                        origin = j
                        adopted.append(j)
                errors.append(dict(path=c, generation=g, kind=kind, gains=event["gains"],
                                   raw_deltas=event["deltas"],
                                   feedback_delivered=[j for j, nxt in enumerate(later, g+1)
                                                       if arm != "state" and nxt["error"] is None],
                                   new_learn_judge_adopted=adopted,
                                   adoption_and_subsequent_decision=used))
        report[arm] = dict(actions=dict(counts), valid_after_g1=len(decisions),
                           failures_by_generation=[sum(bool(paths[f"{c}-{arm}"][i]["error"])
                                                       for c in CHAINS) for i in range(5)],
                           governed_by_different_judge=sum(d["different_judge"] for d in decisions),
                           action_changed_from_g1=sum(d["action"] != d["g1_action"] for d in decisions),
                           error_counts=dict(Counter(e["kind"] for e in errors)), errors=errors)
        if arm == "learn":
            report[arm]["valid_decisions"] = decisions
            report[arm]["errors_followed_by_new_judge_use"] = sum(
                bool(e["adoption_and_subsequent_decision"]) for e in errors)
    return dict(arms=report, unique_delivered_slots_after_g1=len(all_offers))


def support(k):
    """Bound on the positive paired mean divided by its combined SE."""
    if k == 0:
        return dict(max_ratio=None, status="identical_on_every_path")
    if k == N:
        return dict(max_ratio=None, status="no_finite_support_bound")
    bound = sqrt((N-1)*k/(N-k))
    # With constant group gains on each path, equal nonzero path means attain it.
    means = [1]*k+[0]*(N-k)
    check(isclose((k/N)/sqrt(variance(means)/N), bound), "Ratio derivation")
    return dict(max_ratio=bound, status=("positive_lower_limit_impossible" if bound <= CRITICAL
                                          else "not_ruled_out"))


def comparisons(checkpoints):
    rows = {}
    for layer, field in (("ranking", "rule"), ("supervisor", "judge")):
        targets = {"g1": ("learn", 1), "g3": ("learn", 3), "reset": ("reset", 5),
                   "fixed": ("fixed", 5), "state": ("state", 5)}
        if layer == "ranking":
            targets.update(common_g1=("common_learn", 1), common_reset=("common_reset", 5))
        else:
            targets["g0"] = "learn", 0
        rows[layer] = {}
        for label, (ref, g) in targets.items():
            method = "common_learn" if label.startswith("common_") else "learn"
            changed = [c for c in CHAINS if checkpoints[f"{c}-{method}"][5][field]
                       != checkpoints[f"{c}-{ref}"][g][field]]
            rows[layer][label] = dict(changed_paths=changed, k=len(changed),
                                      **support(len(changed)))
    return rows


def main():
    ledger = read(ROOT/"decisions.json")
    development = read(ROOT/"development.json")
    plan = read(ROOT/"delivery_fits.json")["plan"]
    paths = ledger["histories"]
    check(set(paths) == {f"{c}-{a}" for c in CHAINS for a in ARMS}, "Path coverage")
    receipt_summary = receipts(paths, ledger["usage"], development)
    masks = [(c, g) for c in CHAINS for g in range(1, 6)
             if any(paths[f"{c}-{a}"][g-1]["error"] for a in ARMS)]
    counts = plan["counts"]
    failed = receipt_summary["logical"]["failures"]
    check(set(masks) == {(m["path"], m["generation"]) for m in plan["masks"]}
          and counts == dict(masked_path_generations=len(masks), logical_failures=failed,
                             withheld_deliveries=4*len(masks)-failed), "Delivery masks")
    result = dict(scope="Descriptive development and fit audit only", receipts=receipt_summary,
                  decisions=exposure(paths, development, plan), synchronized=counts,
                  critical=CRITICAL, path_count=N, possible_ratio_bounds=[support(k) for k in range(N+1)],
                  contrasts={mode: comparisons(plan[mode]) for mode in ("unmasked", "masked")})
    print(json.dumps(result, sort_keys=True, allow_nan=False, indent=2))


if __name__ == "__main__":
    main()
