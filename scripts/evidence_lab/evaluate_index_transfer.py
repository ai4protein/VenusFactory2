"""Out-of-source comparison of ranking and substitution calibration."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from math import fsum, isfinite
from pathlib import Path

from scripts.evidence_lab import evaluate_inheritance as earlier, index_calibration, mesh_panel
from scripts.evidence_lab import score_trial_learning as scoring

run = earlier.run
ROOT = run.ROOT
BASE = ROOT/"docs/rsi/index-transfer"
MAIN = "active_meta"
COMPARATORS = ("active_direct", "empirical_meta", "zero", "trial_all", "active_no_withdraw",
               "frozen_meta", "state_meta", "active_g1")
METHODS = (MAIN, *COMPARATORS[:-1], "state_direct", "frozen_direct", "empirical_direct", "keep")
FILES = ("panel.json", "results.json", "evaluation.json")


def score(result):
    """All eight differences refer to the same path, document pair and supplier split."""
    table, support = result["losses"], result["support"]
    n = support["pairs"]
    if (set(table) != set(METHODS) or type(n) is not int or n < 30
            or support["groups"] != 2*n):
        raise ValueError("Unbalanced methods or groups")
    paths = [str(c) for c in scoring.CHAINS]
    means = {}
    for method in METHODS:
        if set(table[method]) != set(paths):
            raise ValueError("Missing path")
        for c in paths:
            values = table[method][c]
            if (len(values) != 6 or any(len(v) != n for v in values)
                    or any(type(x) not in (int, float) or not isfinite(x) or not 0 <= x <= 100
                           for v in values for x in v)):
                raise ValueError("Invalid checkpoint losses")
        means[method] = [fsum(x for c in paths for x in table[method][c][g])/(6*n)
                         for g in scoring.GENERATIONS]
    contrasts = {}
    for item in COMPARATORS:
        method, g = (MAIN, 1) if item == "active_g1" else (item, 5)
        gains = [[a-b for a, b in zip(table[method][c][g], table[MAIN][c][5], strict=True)]
                 for c in paths]
        estimate = scoring._estimate(gains)
        for suffix in ("by", "leave"):
            estimate[suffix+"_pair"] = estimate.pop(suffix+"_topic")
        estimate["pair_se"] = estimate.pop("topic_se")
        contrasts[item] = estimate
    return dict(trajectories=means, contrasts=contrasts, critical_t=scoring.CRITICAL,
                adequate_support=min(support["positive"], support["negative"]) >= 10)


def inputs(base):
    code = ("evaluate_index_transfer", "index_calibration", "mesh_panel", "fetch_mesh_records",
            "score_trial_learning", "trial_transfer", "trial_citations", "inheritance_transfer",
            "relish_corpus", "attribution_corpus", "run_inheritance", "run_trial_learning")
    files = [Path(__file__).with_name(name+".py") for name in code]
    files += [Path(run.policy.__file__).with_name(name+".py") for name in (
        "generator_inheritance", "trial_learning", "decision_memory", "feedback_attribution", "screening")]
    files += [base/"PROTOCOL.md", base.parent/"trial-learning"/"decisions.json",
              base.parent/"trial-learning"/"evaluation.json",
              base.parent/"generator-inheritance"/"analysis.json",
              base.parent/"generator-inheritance"/"dispatch.json"]
    return {p.relative_to(ROOT).as_posix(): run.digest(p) for p in files}


def guard(base):
    run.check(base.is_dir() and not base.is_symlink(), "Study directory")
    for name in (*FILES, "plan.json", "inventory.json"):
        run.check(not (base/name).is_symlink(), "Indirect archive")


def plan(base=BASE):
    guard(base)
    run.check(not any((base/k).exists() for k in (*FILES, "plan.json", "inventory.json")),
              "Cannot change the analysis")
    run.check(not (base.parent/"generator-inheritance"/"panel.json").exists(),
              "Inheritance study already assessed")
    record = dict(frozen=datetime.now(timezone.utc).isoformat(), inputs=inputs(base))
    run.verify(base/"plan.json", record, create=True)
    print("Plan", record["frozen"], run.digest(base/"plan.json"))


def validate(base):
    guard(base)
    run.check(run.read(base/"plan.json")["inputs"] == inputs(base), "Inputs changed")


def inventory(cache, base=BASE):
    validate(base)
    run.check(not any((base/f).exists() for f in FILES), "Already assessed")
    value = mesh_panel.build(cache)
    run.verify(base/"inventory.json", value, create=True)
    print("Inventory", value["topics"], "groups,", value["reviews"], "queries,", value["candidates"], "candidates")


def evaluate(cache=None, *, create=False, base=BASE):
    validate(base)
    folder, prior = (base.parent/k for k in ("generator-inheritance", "trial-learning"))
    if create:
        run.check(cache is not None and not (base/"evaluation.json").exists(), "Missing source or already opened")
    else:
        run.check((base/"evaluation.json").is_file(), "Missing result receipt")
    earlier.validate(folder)
    record = run.read(folder/"evaluation.json")
    for name in ("decisions.json", "locked.json", "results.json"):
        run.check(record[folder.name+"/"+name] == run.digest(folder/name), "Changed inheritance ledger")
    donors, population = run.earlier.collect(prior), run.collect(folder)
    meta = run.read(base/"inventory.json")
    if cache is not None:
        run.check(mesh_panel.build(cache) == meta, "New source")
        rebuild = earlier.previous.canonical(mesh_panel.build(cache, score=True))
        run.check(rebuild["meta"] == meta, "Inventory changed")
        run.verify(base/"panel.json", rebuild, create=create)
    panel = run.read(base/"panel.json")
    run.check(panel["meta"] == meta and len(panel["rows"]) == len(panel["strict"]) == meta["topics"],
              "Inventory mismatch")
    results = {}
    for field in ("rows", "strict"):
        value = index_calibration.analyse(population["histories"], donors["histories"], panel[field])
        results[field] = dict(**value, statistics=score(value))
        print(field, value["support"]["pairs"], "pairs", "support", results[field]["statistics"]["adequate_support"])
    run.verify(base/"results.json", earlier.previous.canonical(results), create=create)
    names = [base/k for k in ("plan.json", "inventory.json", "panel.json", "results.json")]
    names.append(folder/"evaluation.json")
    run.verify(base/"evaluation.json", {p.parent.name+"/"+p.name: run.digest(p) for p in names}, create=create)
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--plan", action="store_true")
    group.add_argument("--inventory", type=Path)
    group.add_argument("--open", type=Path)
    group.add_argument("--verify-source", type=Path)
    options = parser.parse_args()
    if options.plan:
        plan()
    elif options.inventory:
        inventory(options.inventory)
    else:
        evaluate(options.open or options.verify_source, create=options.open is not None)
