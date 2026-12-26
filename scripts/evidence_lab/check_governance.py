"""Independent, standard-library governance replay. Requires an existing seal AND results.

Reuses only the independent ranking auditor. No model requests, writing, scoring
modules or production decision functions. External input starts at the aggregate
cohort counts, not the CLEF runs. Verifies local arithmetic and integrity, not
chronology, unseen labels, provider identity, actual charges or model intent.
"""
from __future__ import annotations

import argparse
import json
import math
from collections import Counter, defaultdict
from itertools import combinations, permutations
from pathlib import Path

if __package__:
    from . import check_screening_results as independent
else:
    import check_screening_results as independent

BASE = independent.STUDY / "governance"
ARMS = ("history", "state")
INITIAL = dict(gate=0, audit=0, carry=0, penalty=0)
SIMPLE = dict(INITIAL, gate=-10000, carry=50)
ERRORS = ("false_accept", "false_reject", "false_rollback")
CHAINS = range(1, 7)
require, compare = independent.require, independent.compare
sha, decode = independent.sha, independent.decode


def call_name(chain, arm, generation):
    return f"g{generation}-c{chain}-" + ("shared" if generation == 1 else arm)


def sealed(folder):
    """Check both publication markers before reading any receipts or external data."""
    for name in ("locked.json", "results.json"):
        path = folder / name
        require(path.is_file() and not path.is_symlink(), f"Requires pre-existing {name}")
    lock = decode((folder / "locked.json").read_bytes())
    raw = (folder / "dispatch.json").read_bytes()
    require(sha(raw) == lock["plan"], "Modified dispatch")
    config = decode(raw)
    slots = []
    for g in range(1, 5):
        for c in CHAINS:
            arms = ARMS[::-1] if (c + g) % 2 == 0 else ARMS
            slots.extend(call_name(c, a, g) for a in (arms if g > 1 else ["shared"]))
    require(config["slots"] == slots and set(slots) == set(lock["calls"]) and len(slots) == 42, "Bad slot list")
    require((config["requested"], config["effort"], config["timeout"]) == ("gpt-6.3-astra", "ultra", 360),
            "Changed request profile")
    root = folder.resolve().parents[3]
    names = set()
    for name, digest in config["sha"].items():
        path = (root / name).resolve()
        require(path.is_relative_to(root) and path.is_file(), "Invalid dispatch source")
        require(sha(path.read_bytes().replace(b"\r\n", b"\n")) == digest, f"Modified source {name}")
        names.add(path)
    require({folder.resolve() / "PROTOCOL.md", folder.resolve().parent / "locked.json",
             folder.resolve().parent / "external" / "cohorts.json"} <= names, "Incomplete dispatch inputs")
    calls = folder / "calls"
    require(not calls.is_symlink(), "Linked receipt directory")
    entries = list(calls.iterdir())
    require({p.name for p in entries} == {k + ".json" for k in slots}
            and all(p.is_file() and not p.is_symlink() for p in entries), "Pending or unexpected receipts")
    templates, receipts = set(), {}
    for key in slots:
        raw = (calls / (key + ".json")).read_bytes()
        require(sha(raw) == lock["calls"][key], f"Modified receipt {key}")
        row = decode(raw)
        require(row["id"] == key and all(row[k] == config[k] for k in ("requested", "effort")), f"Profile {key}")
        require(sha(row["prompt"].encode()) == row["prompt_sha256"], f"Modified question {key}")
        templates.add(row["prompt"].rsplit("\n", 1)[0])
        if isinstance(row.get("raw"), str):
            require(sha(row["raw"].encode()) == row["answer_sha256"], f"Modified response {key}")
        if row.get("total_tokens") is not None:
            require(all(type(row[k]) is int and row[k] >= 0 for k in ("input_tokens", "output_tokens", "total_tokens"))
                    and row["total_tokens"] == row["input_tokens"] + row["output_tokens"], f"Usage {key}")
        receipts[key] = row
    require(len(templates) == 1, "Inconsistent prompt templates")
    return config, receipts


def proposal(row):
    if row.get("error"):
        return None, row["error"]
    try:
        request = decode(row.get("raw"))
        require(type(request) is dict and set(request) == {"hypothesis", "falsifier", "rationale", "program"}
                and all(type(x) is str and x.strip() for x in request.values()), "Missing field")
        plan = decode(request["program"])
        require(type(plan) is dict and plan.keys() == INITIAL.keys(), "Invalid policy")
        bounds = {"gate": (-10000, 1000), "audit": (-1000, 1000), "carry": (0, 100), "penalty": (-100, 100)}
        for name, (low, high) in bounds.items():
            require(type(plan[name]) is int and low <= plan[name] <= high, "Invalid parameter")
        return plan, None
    except (TypeError, ValueError, RecursionError):
        return None, "invalid_program"


def development_data(study):
    """Rebuild the earlier calls and development choices, without using original test scores."""
    calls, blocks = independent.inputs(study)
    histories, records = independent.reconstruct(calls, blocks)
    compare(records, decode((study / "decisions.json").read_bytes()), "earlier decisions")
    reviews = [r for key, rows in blocks.items() if key != "test" for r in rows]
    return design(reviews, [r for c in CHAINS for r in histories["feedback", c]])


def design(reviews, feedback):
    options = list(independent.policies().values())
    pairs = []
    for left, right in combinations(range(7), 2):
        flip = int(sha(f"vf-dir|{left}|{right}".encode())[:2], 16) % 2
        pairs.append((options[right], options[left]) if flip else (options[left], options[right]))
    pairs.extend((r["parent"], r["proposal"]) for r in feedback if r["proposal"] is not None)
    families = sorted({r.family for r in reviews}, key=lambda x: sha(("vf-block|" + x).encode()))
    blocks = [[] for _ in range(8)]
    for position, key in enumerate(families):
        blocks[position % 8].append(key)
    require(all(len(b) >= 3 for b in blocks), "Too few development families")
    panels = [[] for _ in blocks]
    for incumbent, candidate in pairs:
        old = independent.family_scores(reviews, incumbent)
        new = independent.family_scores(reviews, candidate)
        for contrasts, group in zip(panels, blocks, strict=True):
            contrasts.append(tuple(new[k] - old[k] for k in group))
    return blocks, panels


def choose(policy, x, y):
    if isinstance(policy, str):
        return policy
    x, y = 10000 * x, 10000 * y
    if x <= policy["gate"] + 1e-9:
        return "reject"
    value = y + (policy["carry"] * (x - y) - policy["penalty"] * abs(x - y)) / 100
    return "accept" if value > policy["audit"] + 1e-9 else "rollback"


def triples(deltas, policy):
    """Each ordered assignment of distinct gate, audit and follow-up families."""
    for i, j in permutations(range(len(deltas)), 2):
        action = choose(policy, deltas[i], deltas[j])
        for k, delta in enumerate(deltas):
            if k == i or k == j:
                continue
            loss = max(0.0, -delta if action == "accept" else delta)
            event = "tie" if abs(delta) < 1e-12 else ("false_" + action if loss else "correct")
            yield (i, j, k), action, event, loss


def profile(policy, panel):
    costs = defaultdict(list)
    for delta in panel:
        for _, _, event, loss in triples(delta, policy):
            costs[event].append(loss)
    n = sum(map(len, costs.values()))
    require(n > 0, "Empty training panel")
    parts = {k: math.fsum(values) / n for k, values in costs.items()}
    return dict(regret=math.fsum(parts.values()), counts={k: len(v) for k, v in costs.items()}, contributions=parts)


def advance(before, candidate, failure, panels):
    record = dict(before=before, proposal=candidate, error=failure)
    require((candidate is None) == bool(failure), "Bad failure state")
    if failure:
        return dict(record, action="failed", after=before)
    evidence = []
    for panel in panels:
        old = profile(before, panel)
        new = profile(candidate, panel)
        evidence.append(dict(old=old, new=new, gain=old["regret"] - new["regret"]))
    choice = choose(before, *(item["gain"] for item in evidence))
    return dict(record, evidence=evidence, action=choice, after=candidate if choice == "accept" else before)


def visible(item):
    message = {key: item[key] for key in ("before", "proposal", "action")}
    if item["proposal"] is not None:
        message["blocks"] = []
        for detail in item["evidence"]:
            block = {name: {k: round(1e4 * detail[name]["contributions"].get(k, 0), 3) for k in ERRORS}
                     for name in ("old", "new")}
            message["blocks"].append(dict(block, gain=round(1e4 * detail["gain"], 3)))
    return message


def replay(receipts, panels):
    decisions, paths = [], {}
    proposals = {k: proposal(v) for k, v in receipts.items()}
    for c in CHAINS:
        for arm in ARMS:
            path = []
            incumbent = INITIAL
            for g in range(1, 5):
                name = call_name(c, arm, g)
                prompt = decode(receipts[name]["prompt"].rsplit("\n", 1)[-1])
                context = [visible(x) for x in path] if arm == "history" else []
                compare(dict(chain=c, round=g, current=incumbent, history=context), prompt, f"prompt/{name}")
                entry = advance(incumbent, *proposals[name], panels[2*g-2:2*g])
                incumbent = entry["after"]
                decisions.append(dict(entry, chain=c, arm=arm, gen=g, slot=name))
                path.append(entry)
            paths[c, arm] = path
    return paths, decisions


def directed(deltas, policy):
    """Re-average the explicit triples remaining after each family deletion."""
    actions, errors = Counter(), Counter()
    losses = []
    for group, name, event, cost in triples(deltas, policy):
        actions[name] += 1
        errors[event] += 1
        losses.append((group, cost))
    n = len(deltas)
    require(len(losses) == math.perm(n, 3) > 0, "Incomplete directional comparisons")
    estimates = [independent.mean([x for _, x in losses])]
    for removed in range(n):
        retained = [x for group, x in losses if removed not in group]
        require(len(retained) == math.perm(n - 1, 3) > 0, "Bad family deletion")
        estimates.append(independent.mean(retained))
    return dict(actions=dict(actions), errors=dict(errors), regret=estimates)


def select(paths, strategy, generation, c):
    if strategy in ("simple", "keep", "replace"):
        return {"simple": SIMPLE, "keep": "reject", "replace": "accept"}[strategy]
    if generation == 0:
        return INITIAL
    path = paths[c, "state" if strategy == "state" else "history"]
    step = path[generation - 1]
    if strategy == "direct":
        return step["proposal"] or step["before"]
    return step["after"]


def analysis(rows, paths):
    values = defaultdict(list)
    require(len({r["topic"] for r in rows}) == len(rows), "Duplicate topic")
    for r in rows:
        n, budget, pos = r["n"], r["budget"], r["positives"]
        require(n >= 100 and n // 5 == budget and 4 <= pos <= n and all(
            0 <= r[k] <= min(pos, budget) for k in ("proposal", "parent")), "Bad topic totals")
        values[r["family"]].append((r["proposal"] - r["parent"]) / pos)
    labels = sorted(values)
    require(len(labels) >= 6, "Insufficient families")
    deltas = [independent.mean(values[k]) for k in labels]
    vectors = defaultdict(list)
    panels, cache = [], {}
    for arm in (*ARMS, "direct", "simple", "keep", "replace"):
        for g in range(5):
            for c in CHAINS:
                policy = select(paths, arm, g, c)
                key = json.dumps(policy, sort_keys=True)
                if key not in cache:
                    cache[key] = directed(deltas, policy)
                result = cache[key]
                vectors[arm, g].append(result["regret"])
                panels.append(dict(arm=arm, gen=g, chain=c, rule=policy, **result))

    def reduction(a, b):
        return independent.difference(vectors[a], vectors[b], 1)

    curves = {name: [independent.uncertainty(vectors[name, g]) for g in range(5)]
              for name in (*ARMS, "direct", "simple")}
    contrasts = {}
    for name in ("initial", "state", "direct", "simple", "keep", "replace"):
        control = ("history", 0) if name == "initial" else (name, 4)
        contrasts[name] = independent.uncertainty(reduction(control, ("history", 4)),
                                                 name in {"initial", "state", "direct"})
    for g in range(1, 5):
        step = reduction(("history", g - 1), ("history", g))
        contrasts[f"G{g}"] = independent.uncertainty(step)
    early = reduction(("history", 0), ("history", 2))
    late = reduction(("history", 2), ("history", 4))
    contrasts["acceleration"] = independent.uncertainty(independent.difference(late, early, 1))
    return dict(families=labels, topics=len(rows), panels=panels, curves=curves, contrasts=contrasts)


def verify(folder):
    config, calls = sealed(folder)
    families, blocks = development_data(folder.parent)
    require(config["families"] == families, "Development blocks differ from dispatch")
    paths, decisions = replay(calls, blocks)
    decision_error = compare(decisions, decode((folder / "decisions.json").read_bytes()), "governance decisions")
    usage = []
    for key, row in calls.items():
        summary = {k: row.get(k) for k in independent.USAGE}
        summary["error"] = proposal(row)[1]
        usage.append(summary)
    independent.compare_csv(folder / "usage.csv", usage)

    cohorts = decode((folder.parent / "external/cohorts.json").read_bytes())
    rows = cohorts["rows"]
    require({r["year"] for r in rows} == {2017, 2018}, "Unexpected years")
    expected = {str(y): analysis([r for r in rows if r["year"] == y], paths) for y in (2017, 2018)}
    observed = decode((folder / "results.json").read_bytes())
    result_error = compare(expected, observed)
    require(sealed(folder) == (config, calls), "Receipts changed during replay")
    return dict(
        original_calls=60, development_families=sum(map(len, families)), training_pairs=len(blocks[0]),
        governance_calls=len(calls), linked_decisions=len(decisions), actions=dict(Counter(x["action"] for x in decisions)),
        recorded_tokens=sum(x["total_tokens"] or 0 for x in usage),
        missing_token_totals=sum(x["total_tokens"] is None for x in usage),
        failed_calls=dict(Counter(x["error"] for x in usage if x["error"])),
        years={y: dict(topics=v["topics"], families=len(v["families"]), panels=len(v["panels"]),
                       contrasts=len(v["contrasts"])) for y, v in expected.items()},
        max_abs_error=dict(decisions=decision_error, results=result_error),
        coverage="Independent replay from primary rank files, recorded responses and external topic counts. "
                 "No raw CLEF or text reconstruction, identity confirmation, chronology or billing verification.",
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--study", type=Path, default=BASE)
    print(json.dumps(verify(cli.parse_args().study), indent=2))
