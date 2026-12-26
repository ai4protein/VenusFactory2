"""Rebuild the inherited-generator development ledger from an offline archive.

The inputs are historical rank tables, receipts and commitments. No external
test outcomes or model clients are needed. This checks recorded usage and
event ordering, not a provider's identity, invoice or clock.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime
import json
from math import fsum, isfinite
from pathlib import Path

from scripts.evidence_lab import check_trial_ledger as trial


audit = trial.audit
check = audit.check
ROOT = trial.ROOT
STUDY = "docs/rsi/generator-inheritance"
MODELS = ("active", "frozen", "state")
PREFIX = "8abdb14f4cba74064f7bf8da94ebb0925267e082891fca25054c172f9b46801a"
INPUTS = (
    f"{STUDY}/PROTOCOL.md",
    *(f"docs/rsi/decision-memory/{s}.json" for s in ("dispatch", "development", "transfer")),
    *(f"scripts/evidence_lab/{s}.py" for s in (
        "run_inheritance", "run_trial_learning", "run_feedback", "run_attribution", "run_memory",
        "memory_panel", "fetch_replication_titles", "score_inheritance", "inheritance_transfer")),
    *(f"src/agent/scientist/evidence_lab/{s}.py" for s in (
        "generator_inheritance", "trial_learning", "feedback_attribution", "decision_memory", "screening")),
    *(f"src/agent/scientist/literature_fallback/{s}.py" for s in ("desktop", "accounting")),
)


def schedule():
    for g in audit.ROUNDS:
        for chain in audit.CHAIN:
            for i in range(1 if g == 1 else 3):
                arm = "shared" if g == 1 else MODELS[(g + 2*chain + i) % 3]
                yield chain, g, arm, f"g{g}-c{chain}-{arm}"


def materials(files):
    def table(name):
        return audit.loads(files[f"docs/rsi/decision-memory/{name}.json"])

    historical = audit.Scores(table("development")["rows"])
    expert = audit.Scores(table("transfer")["rows"], expert=True)
    design = audit.design(historical)
    audit.compare(design, table("dispatch")["design"], "Historical assignment")
    check(design["anchor"] == [0, 1, 0, 0, 0], "Expected coverage reference")
    sources = (("historical", historical, set(historical.topics)-set(design["calibration"]), 510, 165),
               ("expert", expert, set(expert.topics), 151, 45))
    plans, training = {}, {}
    for chain in audit.CHAIN:
        plan, blocks = {}, [Counter() for _ in range(15)]
        for label, data, ids, size, take in sources:
            check(len(ids) == size, "Unexpected historical support")
            plan[label] = audit.split(ids, f"inherit-{label}-{chain}")[0][:take]
            for block, histogram in enumerate(blocks):
                for group in plan[label][block::15]:
                    for comparisons in audit.trials(data, design, group):
                        histogram.update(comparisons)
        check(all(sum(h.values()) == 1260 for h in blocks), "Unequal development budget")
        plans[str(chain)] = plan
        training[chain] = blocks
    return plans, training


def timing(records):
    """Within-round jobs may overlap. No job may see a later round prematurely."""
    previous = None
    for generation in audit.ROUNDS:
        starts, ends = [], []
        for _, g, _, slot in schedule():
            if g != generation:
                continue
            row = records[slot]
            check(all(type(row[k]) is str for k in ("started", "finished")), "Missing timestamps")
            start, end = (datetime.fromisoformat(row[k]) for k in ("started", "finished"))
            check(start.utcoffset() is not None and end.utcoffset() is not None
                  and end >= start, "Invalid request interval "+slot)
            starts.append(start)
            ends.append(end)
        check(previous is None or min(starts) >= previous, "Cross-generation overlap")
        previous = max(ends)


def accounting(records):
    totals = audit.accounting(records)
    for key in ("seconds", "cost_usd"):
        values = []
        for row in records:
            v = row.get(key)
            if v is None and key == "cost_usd":
                continue
            check(type(v) in (int, float) and isfinite(v) and v >= 0, "Invalid "+key)
            values.append(v)
        totals[key] = dict(known=fsum(values) if values else None, unknown=len(records)-len(values))
    return totals


def receipt(row, slot, context):
    check(row["id"] == slot and row["requested"] == audit.MODEL and row["effort"] == "ultra",
          "Request profile "+slot)
    prefix, linebreak, suffix = row["prompt"].rpartition("\n")
    check(linebreak and audit.digest(prefix + linebreak) == PREFIX and
          audit.digest(row["prompt"]) == row["prompt_sha256"], "Prompt digest "+slot)
    check(suffix == json.dumps(context, sort_keys=True, separators=(",", ":")), "Prompt history "+slot)
    check(type(row.get("reconnections", 0)) is int and row.get("reconnections", 0) >= 0,
          "Invalid reconnect count")
    check(type(row.get("https_retry", False)) is bool, "Invalid retry marker")
    raw, error = row.get("raw"), row.get("error")
    if isinstance(raw, str):
        check(row.get("answer_sha256") == audit.digest(raw), "Answer digest "+slot)
        check((len(raw) > 8000) == (error == "oversize_response"), "Unexpected answer length")
    else:
        check(raw is None and error and not row.get("answer_sha256"), "Missing answer "+slot)
    if error is not None:
        check(type(error) is str and error.strip(), "Missing failure reason")
        return None, error
    check(type(row.get("exit")) is int and row["exit"] == 0 and not row.get("model_unavailable"),
          "Undeclared failure "+slot)
    try:
        return trial.generator(raw), None
    except (ValueError, TypeError, RecursionError):
        return None, "invalid_generator"


def context_history(arm, path, past):
    check(arm in MODELS and len(past) == 3*len(path), "Misaligned prompt history")
    if arm == "state" or not path:
        return {}
    cells = {label: [0]*9 for label in audit.CELLS}
    for j, block in enumerate(past):
        event = path[j//3]
        rule = event["before"]
        if arm == "active":
            if j % 3 == 1 and not event["error"]:
                rule = event["during"]
            elif j % 3 == 2:
                rule = event["after"]
        for (x, y, z), n in block.items():
            _, costs = trial.outcome(rule, x, y, z)
            bucket = cells[audit.sign(x)+audit.sign(y)]
            for k, value in enumerate((1, x, y, z, *costs)):
                bucket[k] += n*value
    fields = ("before", "generator", "proposal", "gains", "action", "costs")
    events = [dict(failed=True) if e["error"] else {k: e[k] for k in fields} for e in path]
    return dict(cells=list(cells.values()), upgrades=events)


def incumbent(path, past, empirical=False):
    check(3*len(path) == len(past), "Unexpected calibration window")
    if empirical:
        return None, path[-1]["after"] if path else trial.INITIAL, None
    inherited = path[-1]["retained"] if path else None
    if inherited is None:
        return None, trial.INITIAL, None
    rule, fit = trial.nominate(inherited, past)
    return inherited, rule, fit


def reconstruct(training, records):
    """Rebuild the applied rule at each stage and both generator fits from past blocks."""
    usage, histories = {}, {}
    for chain in audit.CHAIN:
        blocks = training[chain]
        check(len(blocks) == 15, "Expected fifteen development blocks")
        for arm in (*MODELS, "empirical"):
            path = []
            for g in audit.ROUNDS:
                index = 3*(g-1)
                past, fresh = blocks[:index], blocks[index:index+3]
                inherited, parent, fit = incumbent(path, past, arm == "empirical")
                slot = proposal = error = None
                if arm != "empirical":
                    slot = f"g{g}-c{chain}-" + ("shared" if g == 1 else arm)
                    context = dict(chain=chain, round=g, current_search=inherited, incumbent=parent,
                                   history=context_history(arm, path, past))
                    row = records[slot]
                    proposal, error = receipt(row, slot, context)
                    usage[slot] = dict({k: row.get(k) for k in trial.USAGE}, error=error)
                event = trial.transition(parent, proposal, error, slot, past, fresh)
                accepted = event.get("action") == "accept"
                event.update(inherited=inherited, calibration=fit, retained=proposal if accepted else inherited)
                path.append(event)
            histories[f"{chain}-{arm}"] = path
    check(set(usage) == set(records) and len(usage) == 78, "Request coverage")
    for g in audit.ROUNDS:
        check(any(not v["error"] for k, v in usage.items() if k.startswith(f"g{g}-")),
              "Collection continued after a failed round")
    return dict(histories=histories, usage=usage)


def verify(root=ROOT):
    root = Path(root).resolve()
    base = root/STUDY
    folder = base/"calls"
    slots = [name for _, _, _, name in schedule()]
    check(folder.is_dir() and not folder.is_symlink() and
          {f.name for f in folder.iterdir()} == {s+".json" for s in slots}, "Inheritance receipt coverage")
    raw = {s: audit.content(folder/(s+".json")) for s in slots}
    dispatch = audit.content(base/"dispatch.json")
    seal = audit.content(base/"locked.json")
    audit.compare(dict(dispatch=audit.digest(dispatch), receipts={s: audit.digest(x) for s, x in raw.items()}),
                  audit.loads(seal), "Inheritance seal")
    records = {s: audit.loads(data) for s, data in raw.items()}
    timing(records)
    totals = accounting(list(records.values()))
    by_arm = {a: accounting([r for k, r in records.items() if k.endswith("-"+a)]) for a in ("shared", *MODELS)}
    files = {k: audit.content(root/k) for k in INPUTS}
    plans, training = materials(files)
    audit.compare(dict(sha={k: audit.digest(v) for k, v in files.items()}, plans=plans, slots=slots,
                       requested=audit.MODEL, effort="ultra", timeout=360, max_chars=8000),
                  audit.loads(dispatch), "Inheritance dispatch")
    expected = reconstruct(training, records)
    decisions = audit.content(base/"decisions.json")
    audit.compare(expected, audit.loads(decisions), "Inheritance decisions")
    failures = {k: row["error"] for k, row in expected["usage"].items() if row["error"]}
    events = [e for path in expected["histories"].values() for e in path]
    check(len(events) == 120, "Incomplete transitions")
    return dict(seal_sha256=audit.digest(seal), decisions_sha256=audit.digest(decisions),
                totals=totals, by_arm=by_arm, failed_slots=failures,
                verified_transitions=len(events), nominations=len(slots)-len(failures),
                recalibrations=sum(e["calibration"] is not None for e in events),
                actions=dict(Counter(e.get("action", "failed") for e in events)))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, default=ROOT)
    print(json.dumps(verify(cli.parse_args().root), sort_keys=True, indent=2))
