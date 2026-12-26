"""Independent offline reconstruction of the 78-call trial-learning ledger.

Uses the standard-library numerical reader from check_memory for the two
archived training sources. Does not import the collector, generator or model
client. No new evaluation data are read. Hashes check internal consistency,
not provider identity, billing or the original acquisition of the rankings.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime
from fractions import Fraction
import json
from math import isfinite
from pathlib import Path

from . import check_memory as audit

ROOT = audit.ROOT
STUDY = "docs/rsi/trial-learning"
MODELS = ("record", "shuffled", "state")
ARMS = (*MODELS, "empirical")
INITIAL = dict(gate=0, carry=50, cuts=[0]*9)
PREFIX = "93fbf425d701109f86690c2d73c81aa98b246ec87b01dfaf8caddb95b3683e05"
INPUTS = (
    f"{STUDY}/PROTOCOL.md",
    *(f"docs/rsi/decision-memory/{name}.json" for name in ("dispatch", "development", "transfer")),
    *(f"scripts/evidence_lab/{name}.py" for name in (
        "run_trial_learning", "run_feedback", "run_attribution", "run_memory", "memory_panel",
        "score_trial_learning", "fetch_trial_titles")),
    *(f"src/agent/scientist/evidence_lab/{name}.py" for name in (
        "trial_learning", "feedback_attribution", "screening")),
    *(f"src/agent/scientist/literature_fallback/{name}.py" for name in ("desktop", "accounting")),
)
USAGE = (*audit.TOKENS, "actual_model", "version", "cost_usd", "reconnections", "https_retry", "seconds")
check = audit.check


def schedule():
    for g in range(1, 6):
        for c in audit.CHAIN:
            for i in range(1 if g == 1 else 3):
                arm = "shared" if g == 1 else MODELS[(c+g+i) % 3]
                yield c, g, arm, f"g{g}-c{c}-{arm}"


def materials(files):
    """Rebuild the reference and assignments from the archived rank columns."""
    def old(name):
        return audit.loads(files[f"docs/rsi/decision-memory/{name}.json"])

    development = audit.Scores(old("development")["rows"])
    expert = audit.Scores(old("transfer")["rows"], expert=True)
    reference = audit.design(development)
    audit.compare(reference, old("dispatch")["design"], "Historical design")
    check(reference["anchor"] == [0, 1, 0, 0, 0], "Expected coverage reference")
    plans, training = {}, {}
    for c in audit.CHAIN:
        plans[str(c)] = {}
        blocks = [[] for _ in range(15)]
        for label, data, n, take in (("historical", development, 510, 165), ("expert", expert, 151, 45)):
            ids = set(data.topics)
            if label == "historical":
                ids.difference_update(reference["calibration"])
            check(len(ids) == n, "Historical family count")
            triples = audit.split(ids, f"staged-{label}-{c}")[0][:take]
            plans[str(c)][label] = triples
            for j, triple in enumerate(triples):
                blocks[j % 15].extend(audit.trials(data, reference, triple))
        counts = [Counter(case for row in b for case in row) for b in blocks]
        check(all(sum(b.values()) == 1260 for b in counts), "Unequal development blocks")
        training[c] = blocks, counts
    return plans, training


def generator(raw):
    obj = audit.loads(raw)
    check(type(obj) is dict and set(obj) == {"program", "rationale", "hypothesis", "falsifier"}
          and all(type(v) is str and v.strip() for v in obj.values()), "Answer shape")
    value = audit.loads(obj["program"])
    check(type(value) is dict and set(value) == {"seed", "axis", "window"}, "Generator fields")
    seed, axis, window = value["seed"], value["axis"], value["window"]
    check(type(seed) is dict and set(seed) == {"gate", "carry", "cuts"}, "Seed fields")
    check(type(seed["cuts"]) is list and len(seed["cuts"]) == 9 and type(seed["carry"]) is int
          and 0 <= seed["carry"] <= 100 and all(type(x) is int and -10001 <= x <= 10000
                                                for x in [seed["gate"], *seed["cuts"]]), "Seed bounds")
    check(type(window) is int and 1 <= window <= 4 and type(axis) is list and len(axis) == 11
          and all(type(x) is int and -10000 <= x <= 10000 for x in axis)
          and abs(axis[1]) <= 100 and any(axis), "Axis or window")
    return value


def receipt(row, slot, context):
    check(row["id"] == slot and row["requested"] == audit.MODEL and row["effort"] == "ultra", "Profile "+slot)
    prompt = row["prompt"]
    prefix, sep, suffix = prompt.rpartition("\n")
    check(audit.digest(prefix+sep) == PREFIX and audit.digest(prompt) == row["prompt_sha256"], "Prompt "+slot)
    check(json.dumps(context, sort_keys=True, separators=(",", ":")) == suffix, "History "+slot)
    start, finish = (datetime.fromisoformat(row[k]) for k in ("started", "finished"))
    check(start.tzinfo and finish.tzinfo and finish >= start, "Timestamps "+slot)
    for k in ("seconds", "cost_usd"):
        x = row.get(k)
        check((x is None and k == "cost_usd") or type(x) in (int, float) and isfinite(x) and x >= 0, k)
    check(type(row.get("reconnections", 0)) is int and row.get("reconnections", 0) >= 0, "Reconnections")
    check(type(row.get("https_retry", False)) is bool, "Retry indicator")
    raw, error = row.get("raw"), row.get("error")
    if type(raw) is str:
        check(row.get("answer_sha256") == audit.digest(raw), "Answer "+slot)
        check((len(raw) > 8000) == (error == "oversize_response"), "Answer length")
    else:
        check(error and not row.get("answer_sha256"), "Missing answer "+slot)
    if error:
        check(type(error) is str and error.strip(), "Failure reason "+slot)
        return None, error
    check(type(row.get("exit")) is int and row["exit"] == 0 and not row.get("model_unavailable"),
          "Unreported failure "+slot)
    try:
        return generator(raw), None
    except (ValueError, TypeError, RecursionError):
        return None, "invalid_generator"


def outcome(rule, x, y, z):
    action = audit.choice(rule, x, y)
    costs = [0]*5
    if action == "reject":
        costs[0], costs[1] = max(y, 0), max(z, 0)
    else:
        costs[2] = max(-y, 0)
        if action == "accept":
            costs[3] = max(-z, 0)
        else:
            costs[4] = max(z, 0)
    return action, costs


def numerator(rule, histogram):
    total = 0
    for (x, y, z), n in histogram.items():
        benefit = (x > rule["gate"])*y + (audit.choice(rule, x, y) == "accept")*z
        total += n*(max(0, y)+max(0, z)-benefit)
    return total


def nominate(program, past):
    """Expand the bounded line search, keeping clipped duplicates and the first tied minimum."""
    seed, window = program["seed"], program["window"]
    center = [seed["gate"], seed["carry"], *seed["cuts"]]
    bounds = [(-10001, 10000), (0, 100)]+[(-10001, 10000)]*9
    hist = Counter()
    for block in past[-3*window:]:
        hist.update(block)
    steps = (0, -1, 1, -2, 2)
    proposals, costs = [], []
    for step in steps:
        values = [min(hi, max(lo, x+step*d)) for x, d, (lo, hi)
                  in zip(center, program["axis"], bounds, strict=True)]
        rule = dict(gate=values[0], carry=values[1], cuts=values[2:])
        proposals.append(rule)
        if hist:
            costs.append(Fraction(numerator(rule, hist), 2*sum(hist.values())))
    chosen = costs.index(min(costs)) if costs else 0
    return proposals[chosen], dict(window=window, candidates=proposals, step=steps[chosen],
                                   costs_bp=[[v.numerator, v.denominator] for v in costs])


def empirical(past):
    """Find the binary sign map and optimize the gate by an integer sweep."""
    hist = Counter()
    for block in past:
        hist.update(block)
    cell_totals = dict.fromkeys(audit.CELLS, 0)
    for (x, y, z), n in hist.items():
        cell_totals[audit.sign(x)+audit.sign(y)] += n*z
    mapped = [10000 if v < 0 else -10001 if v > 0 else 0 for v in cell_totals.values()]
    winner, best = INITIAL, numerator(INITIAL, hist)
    for cuts in (INITIAL["cuts"], mapped):
        trial = dict(gate=-10001, carry=50, cuts=cuts)
        profit = defaultdict(int)
        for (x, y, z), n in hist.items():
            profit[x] += n*(y+(audit.choice(trial, x, y) == "accept")*z)
        # Scan the eligible suffix, starting with all initial checks allowed.
        running = numerator(trial, hist)
        if running < best:
            winner, best = trial, running
        for x in sorted(profit):
            running += profit[x]
            if running < best:
                winner, best = dict(trial, gate=x), running
    return winner


def rotate(cases, seed):
    if len(cases) < 2:
        return cases
    shift = 1+int(audit.digest(seed), 16) % (len(cases)-1)
    return [(case[0], *cases[(i+shift) % len(cases)][1:]) for i, case in enumerate(cases)]


def context_history(c, arm, path, blocks):
    check(len(blocks) == len(path)*3, "Incorrect feedback window")
    if not path or arm == "state":
        return {}
    table = {k: [0]*9 for k in audit.CELLS}
    for j, lines in enumerate(blocks):
        rule = path[j//3]["before"]
        for k, line in enumerate(lines):
            cases = rotate(line, f"trial|{c}|{j}|{k}") if arm == "shuffled" else line
            for x, y, z in cases:
                costs = outcome(rule, x, y, z)[1]
                target = table[audit.sign(x)+audit.sign(y)]
                for i, value in enumerate([1, x, y, z, *costs]):
                    target[i] += value
    completed = [e["gains"] for e in path if e["proposal"] is not None]
    if arm == "shuffled":
        completed = rotate(completed, f"upgrades|{c}|{len(completed)}")
    sequence = iter(completed)
    events = []
    for e in path:
        if e["error"]:
            events.append(dict(failed=True))
        else:
            gains = next(sequence)
            action, costs = outcome(e["before"], *gains)
            events.append(dict(generator=e["generator"], step=e["search"]["step"], proposal=e["proposal"],
                               xyz=gains, action=action, costs=costs))
    return dict(cells=list(table.values()), upgrades=events)


def transition(parent, program, error, slot, past, fresh):
    event = dict(before=parent, generator=program, error=error, proposal=None, after=parent, slot=slot)
    if error:
        return event
    if slot is None:
        candidate = empirical(past)
    else:
        candidate, event["search"] = nominate(program, past)
    changes = [round(Fraction(numerator(parent, block)-numerator(candidate, block), 2*sum(block.values())))
               for block in fresh]
    action, costs = outcome(parent, *changes)
    event.update(proposal=candidate, gains=changes, action=action, costs=costs,
                 during=parent if action == "reject" else candidate,
                 after=candidate if action == "accept" else parent)
    return event


def reconstruct(training, receipts):
    histories, usage = {}, {}
    for c in audit.CHAIN:
        blocks, counts = training[c]
        for arm in ARMS:
            path, current = [], INITIAL
            for g in range(1, 6):
                start = len(path)*3
                slot = program = error = None
                if arm != "empirical":
                    alias = "shared" if g == 1 else arm
                    slot = f"g{g}-c{c}-{alias}"
                    facts = context_history(c, arm, path, blocks[:start])
                    context = dict(chain=c, round=g, incumbent=current, history=facts)
                    row = receipts[slot]
                    program, error = receipt(row, slot, context)
                    usage[slot] = {k: row.get(k) for k in USAGE}
                    usage[slot]["error"] = error
                event = transition(current, program, error, slot, counts[:start], counts[start:start+3])
                path.append(event)
                current = event["after"]
            histories[f"{c}-{arm}"] = path
    return dict(histories=histories, usage=usage)


def verify(root=ROOT):
    root = Path(root).resolve()
    base = root/STUDY
    folder = base/"calls"
    names = [slot for _, _, _, slot in schedule()]
    check(folder.is_dir() and not folder.is_symlink()
          and {f.name for f in folder.iterdir()} == {slot+".json" for slot in names}, "Trial receipt coverage")
    raw = {slot: audit.content(folder/(slot+".json")) for slot in names}
    dispatch = audit.content(base/"dispatch.json")
    lock = audit.content(base/"locked.json")
    audit.compare(dict(dispatch=audit.digest(dispatch), receipts={k: audit.digest(v) for k, v in raw.items()}),
                  audit.loads(lock), "Trial seal")
    records = {k: audit.loads(v) for k, v in raw.items()}
    totals = audit.accounting(list(records.values()))
    by_arm = {a: audit.accounting([r for k, r in records.items() if k.endswith("-"+a)])
              for a in ("shared", *MODELS)}
    files = {name: audit.content(root/name) for name in INPUTS}
    plans, training = materials(files)
    audit.compare(dict(sha={k: audit.digest(v) for k, v in files.items()}, slots=names, requested=audit.MODEL,
                       effort="ultra", timeout=360, max_chars=8000, plans=plans),
                  audit.loads(dispatch), "Trial dispatch")
    ledger = reconstruct(training, records)
    decisions = audit.content(base/"decisions.json")
    audit.compare(ledger, audit.loads(decisions), "Trial decisions")
    failed = {k: v["error"] for k, v in ledger["usage"].items() if v["error"]}
    events = [row for path in ledger["histories"].values() for row in path]
    return dict(seal_sha256=audit.digest(lock), decisions_sha256=audit.digest(decisions),
                totals=totals, by_arm=by_arm, failed_slots=failed,
                verified_transitions=len(events), nominations=len(names)-len(failed),
                actions=dict(Counter(row.get("action", "failed") for row in events)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help="Repository or offline archive root")
    print(json.dumps(verify(parser.parse_args().root), indent=2, sort_keys=True))
