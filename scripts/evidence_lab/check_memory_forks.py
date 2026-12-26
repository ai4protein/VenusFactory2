"""Offline audit of paired one-step continuations from sealed record histories.

No imports of the collector, scoring implementation, or model client. Hashes
establish internal consistency only. They cannot authenticate provider calls,
timing, billing, or pre-registration.
"""
from __future__ import annotations

import argparse
from collections import Counter
from itertools import product
import json
from pathlib import Path

from . import check_memory as audit

ARMS = ("record", "replay")
STAGES = ("proposed", "retained")
POSITIONS = tuple(product(range(2, 6), audit.CHAIN))
INPUTS = (
    *(f"{audit.STUDY}/{f}" for f in ("locked.json", "dispatch.json", "decisions.json", "forks.md")),
    "scripts/evidence_lab/memory_forks.py", "scripts/evidence_lab/score_forks.py",
)


def slot(g, c, arm):
    return f"fork-g{g}-c{c}-{arm}"


def ledger(root):
    folder = root/audit.STUDY/"forks"
    directory = folder/"calls"
    names = [slot(g, c, ARMS[(c+g+j) % 2]) for g, c in POSITIONS for j in (0, 1)]
    audit.check(directory.is_dir() and not directory.is_symlink()
                and {p.name for p in directory.iterdir()} == {n+".json" for n in names},
                "Missing or extraneous fork attempt")
    files = {n: audit.content(directory/(n+".json")) for n in names}
    dispatch = audit.content(folder/"dispatch.json")
    lock = audit.content(folder/"locked.json")
    audit.compare(dict(dispatch=audit.digest(dispatch), receipts={n: audit.digest(v) for n, v in files.items()}),
                  audit.loads(lock), "Fork seal")
    sha = {Path(f).name: audit.digest(audit.content(root/f)) for f in INPUTS}
    audit.compare(dict(sha=sha, slots=names, requested=audit.MODEL, effort="ultra", timeout=360, max_chars=8000),
                  audit.loads(dispatch), "Fork dispatch")
    return audit.digest(lock), {n: audit.loads(v) for n, v in files.items()}


def reconstruct(scores, plan, histories, receipts):
    """Both alternatives use original recorded predecessors, never previous forks."""
    inputs = {c: audit.partition(scores, plan, c) for c in audit.CHAIN}
    usage, pairs = {}, []
    for g, c in POSITIONS:
        names, blocks = inputs[c]
        path = histories[f"{c}-record"][:g-1]
        parent = path[-1]["after"]
        start = 3*len(path)
        pair = dict(chain=c, generation=g)
        for arm in ARMS:
            name = slot(g, c, arm)
            r = receipts[name]
            context = dict(chain=c, generation=g, incumbent=parent, anchor=plan["anchor"], menu=plan["menu"],
                           history=audit.recall(path, blocks[:start], c, arm, plan))
            proposal, failure = audit.audit_slot(r, name, context)
            usage[name] = {k: r.get(k) for k in audit.USAGE}
            usage[name]["error"] = failure
            event = audit.step(scores, parent, proposal, failure, names[start:start+3], blocks[start:start+3],
                               plan["anchor"])
            pair[arm] = dict(event, slot=name)
        pair["identical"] = receipts[pair["record"]["slot"]]["prompt"] == receipts[pair["replay"]["slot"]]["prompt"]
        pairs.append(pair)
    return dict(usage=usage, forks=pairs)


def measure(rows, unit, direction):
    """Rows are (chain, record totals by triple, replay totals by triple)."""
    n = len(rows)
    if not n:
        return dict(record=None, replay=None, pp=None, paired=dict(wins=0, losses=0, ties=0),
                    by_chain={}, leave_chain=None, leave_triple=None)
    m = len(rows[0][1])
    deltas = [[direction*(x-y) for x, y in zip(a, b, strict=True)] for _, a, b in rows]
    margins = list(map(sum, deltas))
    gain = sum(margins)
    chains = sorted({c for c, _, _ in rows})
    by_chain, deletion = {}, []
    for c in chains:
        part = [value for (k, _, _), value in zip(rows, margins, strict=True) if c == k]
        by_chain[str(c)] = sum(part)/(len(part)*m*unit)
        if len(part) < n:
            deletion.append((gain-sum(part))/((n-len(part))*m*unit))
    columns = [(gain-sum(col))/(n*(m-1)*unit) for col in zip(*deltas, strict=True)]
    denom = n*m*unit
    return dict(record=sum(sum(a) for _, a, _ in rows)/denom, replay=sum(sum(b) for _, _, b in rows)/denom,
                pp=gain/denom, by_chain=by_chain, leave_chain=[min(deletion), max(deletion)] if deletion else None,
                leave_triple=[min(columns), max(columns)],
                paired=dict(wins=sum(x > 0 for x in margins), losses=sum(x < 0 for x in margins),
                            ties=margins.count(0)))


def differences(a, b):
    ra, rb = a["rule"], b["rule"]
    wa, wb = a["weights"], b["weights"]
    # Independent of the absolute scale of either nonzero vector.
    same = all(x*sum(wb) == y*sum(wa) for x, y in zip(wa, wb, strict=True))
    return dict(equal_parameters=int(a == b), equal_rules=int(ra == rb), equal_weights=int(wa == wb),
                proportional_weights=int(same)), dict(
                    gate=ra["gate"]-rb["gate"], carry=ra["carry"]-rb["carry"],
                    cuts=[x-y for x, y in zip(ra["cuts"], rb["cuts"], strict=True)],
                    weights=[x-y for x, y in zip(wa, wb, strict=True)])


def external(scores, plan, pairs):
    """Recompute every paired estimate on the graded transfer panel."""
    triples, omitted = audit.split(scores.topics, "external")
    audit.check(len(triples) == 50, "Expected 50 external triples")
    tests = [[v for line in audit.trials(scores, plan, t) for v in line] for t in triples]
    risk_unit = len(tests[0])*100

    def evaluate(state):
        rule = state["rule"]
        actions, losses, credit = [], [], []
        for group, trio in zip(tests, triples, strict=True):
            loss = 0
            for x, y, z in group:
                decision = audit.choice(rule, x, y)
                actions.append(decision)
                loss += audit.cost(decision, z)
            losses.append(loss)
            credit.append(sum(scores.get(f, state["weights"]) for f in trio))
        return actions, losses, credit

    def contrast(pair, stage):
        states = []
        for arm in ARMS:
            row = pair[arm]
            candidate = row["proposal"] if stage == "proposed" else row["after"]
            states.append(candidate if candidate is not None else row["before"])
        counts, delta = differences(*states)
        (a, x, u), (b, y, v) = map(evaluate, states)
        counts.update(comparisons=len(a), action_changes=sum(i != j for i, j in zip(a, b, strict=True)),
                      choice_changes=sum((i == "accept") != (j == "accept") for i, j in zip(a, b, strict=True)),
                      credit_triples_changed=sum(i != j for i, j in zip(u, v, strict=True)))
        return counts, delta, (pair["chain"], x, y), (pair["chain"], u, v)

    ordered = sorted(pairs, key=lambda p: (p["chain"], p["generation"]))
    metrics = {stage: [contrast(p, stage) for p in ordered] for stage in STAGES}

    def summarize(indices, individual=False):
        chosen = [ordered[i] for i in indices]
        valid = [p for p in chosen if all(p[a]["proposal"] is not None for a in ARMS)]
        out = dict(pairs=len(chosen), both_valid=len(valid),
                   failures={a: sum(p[a]["proposal"] is None for p in chosen) for a in ARMS})
        for key in ("anchor_check", "rank", "upgrade"):
            out[key+"_disagreements"] = sum(p["record"][key]["action"] != p["replay"][key]["action"] for p in valid)
        for stage, entries in metrics.items():
            counts = Counter(dict.fromkeys(entries[0][0], 0))
            risk, quality = [], []
            for i in indices:
                values, _, loss, credit = entries[i]
                counts.update(values)
                risk.append(loss)
                quality.append(credit)
            out[stage] = dict(**counts, risk=measure(risk, risk_unit, -1), quality=measure(quality, 300, 1))
            if individual:
                out[stage]["delta"] = entries[indices[0]][1]
        return out

    groups = {"all": summarize(range(len(ordered)))}
    for label, same in (("identical", True), ("different", False)):
        groups[label] = summarize([i for i, p in enumerate(ordered) if p["identical"] == same])
    one = [dict(chain=p["chain"], generation=p["generation"], identical=p["identical"],
                slots={a: p[a]["slot"] for a in ARMS}, **summarize([i], individual=True))
           for i, p in enumerate(ordered)]
    return dict(groups=groups, pairs=one,
                panel=dict(triples=len(triples), omitted=omitted, changes=len(plan["menu"]),
                           pairs=len(one), slots=2*len(one)),
                scope="One-step continuations conditional on recorded parents. Positive gains favour record. "
                      "Repeated triples and parents do not represent independent replications. "
                      "No full-path or causal effect is estimated.")


def verify(root=audit.ROOT):
    root = Path(root)
    base = root/audit.STUDY
    seal, records = ledger(root)
    totals = audit.accounting(list(records.values()))
    by_arm = {a: audit.accounting([r for k, r in records.items() if k.endswith("-"+a)]) for a in ARMS}

    # Validate lineage, including every original history and the transfer table,
    # before trusting recorded states as the parents of the one-step branches.
    original = audit.verify(root)
    scores = audit.Scores(audit.loads(audit.content(base/"development.json"))["rows"])
    plan = audit.design(scores)
    histories = audit.loads(audit.content(base/"decisions.json"))["histories"]
    rebuilt = reconstruct(scores, plan, histories, records)
    audit.compare(rebuilt, audit.loads(audit.content(base/"forks/decisions.json")), "Fork decisions")
    failed = {name: r["error"] for name, r in rebuilt["usage"].items() if r["error"]}
    panel = audit.content(base/"transfer.json")
    audit.check(audit.digest(panel) == original["transfer_sha256"], "Transfer changed")
    results = external(audit.Scores(audit.loads(panel)["rows"], expert=True), plan, rebuilt["forks"])
    error = audit.compare(results, audit.loads(audit.content(base/"forks/results.json")), "Fork evaluation")
    estimates = {label: dict(pairs=g["pairs"], both_valid=g["both_valid"],
                             **{stage: {metric: g[stage][metric]["pp"] for metric in ("risk", "quality")}
                                for stage in STAGES})
                 for label, g in results["groups"].items()}
    return dict(seal_sha256=seal, parent_seal_sha256=original["seal_sha256"],
                transfer_sha256=original["transfer_sha256"], totals=totals, by_arm=by_arm,
                failed_slots=failed, max_abs_error=error, estimates=estimates)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=audit.ROOT, help="Repository or offline archive root")
    print(json.dumps(verify(parser.parse_args().root), sort_keys=True, indent=2))
