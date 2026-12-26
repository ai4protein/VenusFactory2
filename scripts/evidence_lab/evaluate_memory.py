"""Evaluate only sealed decisions. No collection mode and no model calls."""
from __future__ import annotations

import argparse
from statistics import mean

from . import run_memory as run, score_memory

dm = run.dm


def evaluate(paths, design, rows, *, strict=False):
    data = run.panel.Panel(rows, source="expert", strict=strict)
    groups, omitted = run.panel.chunks(data.families, "external")
    if len(groups) < 10 or len({f for g in groups for f in g}) != len(groups)*3:
        raise ValueError("Too few independent triples")
    anchor, menu = design["anchor"], design["menu"]
    common = [data.common(g, anchor, menu) for g in groups]
    favorable = sum(any(z > 0 for t in group for x, y, z in t) for group in common)
    harmful = sum(any(z < 0 for t in group for x, y, z in t) for group in common)
    evidence = dict(beneficial=favorable, harmful=harmful, support=min(favorable, harmful) >= 10)
    initial = dict(rule=dm.START, weights=anchor)
    risks, quality, changes = {}, {}, {}

    def loss(rule):
        return [-dm.utility(rule, block) for block in common]

    def utility(w):
        return [data.average(g, w) for g in groups]

    def pp(values):
        return [float(n/100) for n in values]

    for c in run.CHAINS:
        if not all(paths[c, a][0] == paths[c, "record"][0] for a in dm.ARMS):
            raise ValueError("First proposals must coincide")
        for a in dm.ALL:
            sequence = paths[c, a]
            current = initial
            risk, performance = loss(current["rule"]), utility(current["weights"])
            rr, qq, diagnostics = [pp(risk)], [pp(performance)], []
            for row in sequence:
                if row["before"] != current:
                    raise ValueError("Discontinuous path")
                current = row["after"]
                new_loss = loss(current["rule"])
                new_quality = utility(current["weights"])
                record = dict(error=row["error"])
                if not row["error"]:
                    alternative = row["proposal"]
                    parent = anchor if row["anchor_check"]["action"] == "accept" else row["before"]["weights"]
                    record["rule_gain"] = float((mean(risk)-mean(loss(alternative["rule"])))/100)
                    record["rule_decision"] = row["upgrade"]["action"]
                    record["rank_gain"] = float((mean(utility(alternative["weights"]))-mean(utility(parent)))/100)
                    record["rank_decision"] = row["rank"]["action"]
                    record["return_gain"] = float((mean(utility(anchor))-mean(performance))/100)
                    record["return_decision"] = row["anchor_check"]["action"]
                diagnostics.append(record)
                rr.append(pp(new_loss))
                qq.append(pp(new_quality))
                risk, performance = new_loss, new_quality
            risks[a, c], quality[a, c] = rr, qq
            changes[f"{c}-{a}"] = diagnostics
    score = score_memory.score(risks, quality)
    fixed = [dict(weights=w, utility=float(mean(utility(w))/100)) for w in dm.BANK]
    # Deleting the largest connected family also removes its two paired families.
    sizes = {f: len(tasks) for f, tasks in data.families.items()}
    largest = max(sizes, key=lambda f: (sizes[f], f))
    omitted_group = next((i for i, g in enumerate(groups) if largest in g), None)
    reduced = {}
    if omitted_group is not None and len(groups) > 10:
        def leave_out(table):
            return {k: [[v for j, v in enumerate(col) if j != omitted_group] for col in matrix]
                    for k, matrix in table.items()}
        partial = score_memory.score(leave_out(risks), leave_out(quality))
        reduced = {k: row["pp"] for k, row in partial["contrasts"].items()}
    return dict(triples=groups, omitted=omitted, support=evidence, fixed=fixed,
                largest=dict(size=sizes[largest], triple=omitted_group, removed=reduced),
                results=score, alternatives=changes)


def evaluate_sealed(base=run.BASE, *, write=False):
    if not (base/"locked.json").is_file():
        raise ValueError("Collection not sealed")
    paths, design = run.collect(base)
    transfer = run.read(base/"transfer.json")
    run.check(transfer["meta"] == run.read(base/"inventory.json"), "External sample changed")
    results = dict(transfer=run.inputs(base/"transfer.json"),
                   graded=evaluate(paths, design, transfer["rows"]),
                   strict=evaluate(paths, design, transfer["rows"], strict=True))
    run.verify(base/"results.json", results, create=write)
    print("Checked primary and strict outcomes")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    evaluate_sealed(write=cli.parse_args().write)
