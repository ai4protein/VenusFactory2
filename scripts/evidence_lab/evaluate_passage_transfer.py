"""Lock, reconstruct and replay the passage transfer experiment."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path

from scripts.evidence_lab import passage_panel, passage_transfer as experiment

review = experiment.review
run, ix = review.run, review.ix
BASE = review.ROOT/"passage-transfer"
canonical = review.study.earlier.previous.canonical


def inputs():
    local = ("evaluate_passage_transfer", "passage_transfer", "passage_panel",
             "fetch_passage_titles", "withdrawal_value", "check_passage_policy")
    paths = [Path(__file__).with_name(name+".py") for name in local]
    paths += [BASE/"PROTOCOL.md", review.DEST/"results.json",
              run.BASE/"evaluation.json", review.ROOT/"trial-learning"/"evaluation.json",
              review.study.BASE/"plan.json"]
    review.study.validate(review.study.BASE)
    review.study.earlier.validate(run.BASE)
    for folder in (run.BASE, review.ROOT/"trial-learning"):
        for name, digest in run.read(folder/"evaluation.json").items():
            path = (review.ROOT if "/" in name else folder)/name
            run.check(run.digest(path) == digest, "Historical data changed")
    return {p.relative_to(run.ROOT).as_posix(): run.digest(p) for p in paths}


def lock():
    run.check(not any(BASE.glob("*.json")), "Existing plan or outcome")
    value = dict(utc=datetime.now(timezone.utc).isoformat(), inputs=inputs())
    run.verify(BASE/"plan.json", value, create=True)
    print(value["utc"], run.digest(BASE/"plan.json"))


def validate():
    run.check(run.read(BASE/"plan.json")["inputs"] == inputs(), "Plan changed")


def inventory(cache):
    validate()
    run.check(not any((BASE/f).exists() for f in ("inventory.json", "panel.json", "results.json")),
              "Existing inventory or outcomes")
    value = canonical(passage_panel.build(cache))
    run.verify(BASE/"inventory.json", value, create=True)
    for k in ("train", "test"):
        print(k, value[k]["topics"], "topics", value[k]["candidates"], "candidates")
    print(run.digest(BASE/"inventory.json"))


def evaluate(cache=None, create=False):
    validate()
    meta = run.read(BASE/"inventory.json")
    run.check(meta["train"]["topics"] >= 15 and meta["test"]["topics"] >= 25, "Insufficient topics")
    if create:
        run.check(cache is not None and not (BASE/"evaluation.json").exists(), "Source or receipt error")
    if cache is not None:
        run.check(canonical(passage_panel.build(cache)) == meta, "New inventory")
        panel = canonical(passage_panel.build(cache, score=True))
        run.check(panel["meta"] == meta, "Score cohort differs")
        run.verify(BASE/"panel.json", panel, create=create)
    panel = run.read(BASE/"panel.json")
    run.check(panel["meta"] == meta, "Input mismatch")
    donor_paths = ix.trial._paths(run.earlier.collect(review.ROOT/"trial-learning")["histories"])
    compiled = ix.inherited._compile(run.collect(run.BASE)["histories"])
    result = experiment.analyse(panel, donor_paths, compiled)
    run.verify(BASE/"results.json", canonical(result), create=create)
    receipt = {name: run.digest(BASE/name) for name in ("plan.json", "inventory.json", "panel.json", "results.json")}
    run.verify(BASE/"evaluation.json", receipt, create=create)
    print(result["decisions"])
    print(receipt)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--lock", action="store_true")
    group.add_argument("--inventory", type=Path)
    group.add_argument("--open", type=Path)
    group.add_argument("--verify-source", type=Path)
    args = parser.parse_args()
    if args.lock:
        lock()
    elif args.inventory:
        inventory(args.inventory)
    else:
        evaluate(args.open or args.verify_source, args.open is not None)
