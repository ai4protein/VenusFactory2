"""Post hoc diagnostics of a nine-cell admission rule. Offline verification only."""
from __future__ import annotations

import argparse
import json
from math import fsum
from pathlib import Path

from . import check_memory as audit, check_memory_forks, run_memory as run

gate = run.dm.gate
LABELS = ("graded", "strict")


def cell_statistics(blocks):
    """Accumulate both sides of regret, including zero gains in denominators."""
    values = {cell: [] for cell in gate.CELLS}
    for block in blocks:
        for line in block:
            for x, y, z in line:
                values[gate.CELLS[gate.cell(x, y)]].append(z)
    table = {}
    for key, gains in values.items():
        n = len(gains)
        positive = sum(v > 0 for v in gains)
        negative = sum(v < 0 for v in gains)
        table[key] = dict(n=n, positive=positive, negative=negative, zero=n-positive-negative,
                          p_positive=positive/n if n else None, p_negative=negative/n if n else None,
                          mean_z_bp=sum(gains)/n if n else None,
                          benefit_bp=sum(v for v in gains if v > 0), harm_bp=-sum(v for v in gains if v < 0))
    return table


def mapping(rule):
    actions = {-10001: "accept", 10000: "retain", 0: "mean"}
    return {key: actions[cut] for key, cut in zip(gate.CELLS, rule["cuts"], strict=True)}


def held_out_rules(blocks):
    """Remove a whole triple, including all six orientations and all challengers."""
    return [gate.empirical(blocks[:j]+blocks[j+1:]) for j in range(len(blocks))]


def diagnostics(blocks, historical):
    """A block contains all comparisons for one triple. Positive gains favour the evaluated rule."""
    sizes = [sum(map(len, b)) for b in blocks]
    audit.check(len(sizes) > 1 and len(set(sizes)) == 1 and sizes[0] > 0, "Inconsistent triple sizes")
    cells = cell_statistics(blocks)
    # A tie is a fixed retain action here. Averaging x and y within a tied
    # cell would allow magnitude dependence and would leave the fixed class.
    fixed = dict(gate.AVERAGE, cuts=[-10001 if v["benefit_bp"] > v["harm_bp"] else 10000
                                     for v in cells.values()])
    repeated = lambda rule: [rule]*len(blocks)

    def losses(rules):
        return [gate.regret(rule, block) for rule, block in zip(rules, blocks, strict=True)]

    initial = sum(losses(repeated(gate.AVERAGE)))/len(blocks)

    def measure(rules):
        costs = losses(rules)
        risk = sum(costs)/len(costs)
        return dict(regret_pp=float(risk/100), gain_vs_g0_pp=float((initial-risk)/100),
                    by_triple_pp=[float(v/100) for v in costs])

    loo = held_out_rules(blocks)
    optimum = measure(repeated(fixed))
    check_total = sum(min(v["benefit_bp"], v["harm_bp"]) for v in cells.values())
    audit.check(optimum["regret_pp"] == check_total/(100*sum(sizes)), "Inconsistent cell minimum")
    chains = {c: dict(mapping=mapping(rule), **measure(repeated(rule))) for c, rule in historical.items()}
    mean = {k: fsum(r[k] for r in chains.values())/len(chains) for k in ("regret_pp", "gain_vs_g0_pp")}
    return dict(triples=len(blocks), comparisons=sum(sizes), cells=cells,
                g0=measure(repeated(gate.AVERAGE)),
                retain_all=measure(repeated(dict(gate.AVERAGE, cuts=[10000]*9))),
                accept_all=measure(repeated(dict(gate.AVERAGE, cuts=[-10001]*9))),
                posthoc_fixed=dict(mapping=mapping(fixed), **optimum),
                leave_one_triple_out=dict(mappings=[mapping(rule) for rule in loo], **measure(loo)),
                historical_direct=dict(by_chain=chains, **mean))


def historical_rules(panel, design):
    rules = {}
    for chain in run.CHAINS:
        groups = design["trios"][str(chain)]
        used = [f for trio in groups for f in trio]
        audit.check(len(groups) == 170 and all(len(t) == 3 for t in groups)
                    and len(set(used)) == 510 and set(used) == set(panel.families)-set(design["calibration"]),
                    "Historical family assignment")
        evidence, _ = run.panel.prepare(panel, design, chain)
        rules[str(chain)] = gate.empirical(evidence)
    return rules


def external(rows, design, history, evaluated, *, strict):
    panel = run.panel.Panel(rows, source="expert", strict=strict)
    groups, omitted = run.panel.chunks(panel.families, "external")
    audit.check(len(groups) == 50 and groups == evaluated["triples"] and omitted == evaluated["omitted"],
                "Mismatched external triples")
    blocks = [panel.common(t, design["anchor"], design["menu"]) for t in groups]
    report = diagnostics(blocks, history)
    realized = {}
    for arm in run.dm.ALL:
        risk = evaluated["results"]["arms"][arm]["risk"]
        trajectory = risk["trajectory"]
        audit.check(len(trajectory) == 6, "Incomplete original trajectory")
        audit.compare(report["g0"]["regret_pp"], trajectory[0], "Initial regret")
        audit.compare(trajectory[0]-trajectory[5], risk["g0_to_g5_pp"], "Realized gain")
        realized[arm] = dict(regret_pp=trajectory[5], gain_vs_g0_pp=risk["g0_to_g5_pp"])
    return dict(**report, realized_g5=realized)


def build(root=audit.ROOT):
    base = Path(root)/audit.STUDY
    # No scoring until both receipt sets match their seals and the transfer
    # bytes match the already evaluated panel. Then audit the complete archive.
    for directory in (base, base/"forks"):
        audit.compare(run.receipts.fingerprint(directory), audit.loads(audit.content(directory/"locked.json")),
                      "Receipt seal")
    result_bytes = audit.content(base/"results.json")
    evaluated = audit.loads(result_bytes)
    transfer = audit.content(base/"transfer.json")
    audit.check(audit.digest(transfer) == evaluated["transfer"], "Unevaluated transfer")
    verified = check_memory_forks.verify(root)
    audit.check(verified["transfer_sha256"] == evaluated["transfer"] and result_bytes == audit.content(base/"results.json"),
                "Archive changed during audit")
    source = audit.loads(audit.content(base/"development.json"))
    panel = run.panel.Panel(source["rows"], source="historical")
    design = run.panel.train_design(panel, run.CHAINS)
    audit.compare(design, audit.loads(audit.content(base/"dispatch.json"))["design"], "Development design")
    rules = historical_rules(panel, design)
    rows = audit.loads(transfer)["rows"]
    report = {label: external(rows, design, rules, evaluated[label], strict=label == "strict") for label in LABELS}
    return dict(transfer_sha256=evaluated["transfer"], evaluation_sha256=audit.digest(result_bytes),
                seal_sha256=verified["parent_seal_sha256"], fork_seal_sha256=verified["seal_sha256"],
                historical=dict(families=510, triples_per_chain=170, chains=len(rules)),
                scope="Post hoc diagnostics. External fits use RELISH outcomes. Only constant binary actions "
                      "within the nine sign cells are optimized in posthoc_fixed. No equal-budget inference.",
                **report)


def evaluate(root=audit.ROOT, *, write=False):
    report = build(root)
    path = Path(root)/audit.STUDY/"capacity.json"
    if write and not path.exists():
        run.save(path, report)
    audit.compare(report, audit.loads(audit.content(path)), "Capacity")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Create the diagnostic if absent")
    result = evaluate(write=parser.parse_args().write)
    print(json.dumps({label: {k: v["regret_pp"] for k, v in result[label].items()
                              if isinstance(v, dict) and "regret_pp" in v} for label in LABELS}, indent=2))
