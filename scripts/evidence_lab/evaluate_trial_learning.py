"""Freeze external scoring, assess after the last receipt or replay offline."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from scripts.evidence_lab import run_trial_learning as run, trial_citations, trial_transfer
from scripts.evidence_lab import trial_diagnostics, trial_generators

EXTERNAL = ("panel.json", "results.json", "diagnostics.json", "evaluation.json")
CODE = ("evaluate_trial_learning", "check_trial_learning", "trial_diagnostics", "trial_generators",
        "trial_citations", "trial_transfer", "trec_inventory", "attribution_corpus", "relish_corpus",
        "relish_exclusions", "fetch_relish", "screen_exclusions", "screen_2019_corpus", "collect")


def canonical(value):
    """Reject non-finite data. Preserve the JSON data types saved in the repository."""
    return json.loads(json.dumps(value, allow_nan=False))


def manifest(base):
    files = [base / p for p in ("PROTOCOL.md", "inventory.json", "sources.md",
                                "sensitivity.md", "dispatch.json")]
    files += [Path(__file__).with_name(m+".py") for m in CODE]
    files += [Path(run.policy.__file__).with_name("decision_memory.py")]
    return {p.relative_to(run.ROOT).as_posix(): run.digest(p) for p in files}


def guard(base):
    run.check(base.is_dir() and not base.is_symlink(), "Study directory")
    for name in (*EXTERNAL, "analysis.json", "locked.json", "decisions.json", "dispatch.json",
                 "inventory.json", "calls"):
        run.check(not (base/name).is_symlink(), "Unsafe path "+name)


def freeze(base=run.BASE):
    guard(base)
    run.check(not any((base/p).exists() for p in EXTERNAL), "External outcomes already exist")
    inventory = run.read(base/"inventory.json")
    run.check(inventory["topics"] >= 30 and inventory["reviews"] == 6*inventory["topics"],
              "Insufficient review groups")
    run.verify(base/"analysis.json", manifest(base), create=True)


def panel(base, cache, create):
    inventory = run.read(base/"inventory.json")
    if cache is not None:
        run.check(trial_citations.build(cache) == inventory, "Changed citation inventory")
        value = canonical(trial_citations.build(cache, score=True))
        run.check(value["meta"] == inventory, "Changed citations during construction")
        run.verify(base/"panel.json", value, create=create)
    result = run.read(base/"panel.json")
    run.check(result["meta"] == inventory and len(result["rows"]) == inventory["topics"],
              "Panel inventory mismatch")
    return result


def evaluate(base=run.BASE, *, cache=None, create=False):
    guard(base)
    run.check((base/"locked.json").is_file(), "Complete and seal development before evaluation")
    run.verify(base/"analysis.json", manifest(base), create=False)
    run.check(not create or (cache is not None and not (base/"evaluation.json").exists()),
              "Opening requires local sources and an unsealed evaluation")
    if not create:
        run.check((base/"evaluation.json").is_file(), "Missing evaluation receipt")
    ledger = run.collect(base)
    data = panel(base, cache, create)
    rows = data["rows"]
    results = canonical(trial_transfer.analyse(ledger["histories"], rows))
    run.verify(base/"results.json", results, create=create)
    report = dict(development=trial_diagnostics.development(ledger),
                  directed=trial_diagnostics.external(ledger["histories"], rows, results),
                  generators=trial_generators.analyse(ledger, run.design(base)[1], rows))
    run.verify(base/"diagnostics.json", canonical(report), create=create)
    paths = ("locked.json", "decisions.json", "analysis.json", *EXTERNAL[:-1])
    run.verify(base/"evaluation.json", {p: run.digest(base/p) for p in paths}, create=create)
    print(len(rows), "groups", len(rows)*6, "reviews, eight contrasts and diagnostics verified")
    return results


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    group = cli.add_mutually_exclusive_group()
    group.add_argument("--freeze", action="store_true")
    group.add_argument("--open", type=Path, metavar="CACHE")
    group.add_argument("--verify-source", type=Path, metavar="CACHE")
    args = cli.parse_args()
    if args.freeze:
        freeze()
    else:
        evaluate(cache=args.open or args.verify_source, create=args.open is not None)
