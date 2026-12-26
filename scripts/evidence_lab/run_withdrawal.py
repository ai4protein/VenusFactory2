"""Build a local TREC rank table after identity, rule and request checks pass."""
from __future__ import annotations

import argparse
from pathlib import Path

from scripts.evidence_lab import trec_inventory, withdrawal

run = withdrawal.run
BASE = withdrawal.BASE


def plan(root, history, base=BASE, *, write=False):
    current = base.parent/"decision-memory"
    for where in (current, current/"forks"):
        run.verify(where/"locked.json", run.receipts.fingerprint(where), create=False)
    files = [base/"PROTOCOL.md", base/"sources.md", base/"inventory.json", Path(__file__),
             Path(withdrawal.__file__), Path(trec_inventory.__file__),
             Path(withdrawal.history.__file__), Path(withdrawal.score_memory.__file__),
             Path(__file__).with_name("check_withdrawal.py"), current/"locked.json",
             current/"dispatch.json", current/"decisions.json", current/"forks/locked.json"]
    cfg = {p.relative_to(run.runner.ROOT).as_posix(): run.inputs(p) for p in files}
    if write and not (base/"frozen.json").exists():
        run.check(not any(p.exists() for p in (base/"panel.json", base/"results.json", root/"numeric.json")),
                  "Cannot establish a new freeze after scoring")
    run.verify(base/"frozen.json", cfg, create=write)
    run.verify(base/"inventory.json", trec_inventory.build(root, history), create=False)
    print("Checked metadata inventory and decision sources")


def build(root, history, base=BASE, *, write=False):
    plan(root, history, base)
    current = base.parent/"decision-memory"
    _, design = run.collect(current)
    data = trec_inventory.build(root, history, score=True)
    run.verify(base/"inventory.json", data["meta"], create=False)
    run.verify(root/"numeric.json", data, create=write)
    run.verify(base/"panel.json", withdrawal.pooled(data, design), create=write)
    print("Verified numerical ranks and 16 aggregate scores per pool")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="Local trec05 folder")
    parser.add_argument("history", type=Path, help="Parent of earlier research archives")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--freeze", action="store_true")
    group.add_argument("--write", action="store_true")
    opts = parser.parse_args()
    if opts.freeze:
        plan(opts.root, opts.history, write=True)
    else:
        build(opts.root, opts.history, write=opts.write)
