"""Consume sealed batches of reviewed platform help cases in a private local workspace."""

import argparse
import json
import time
from pathlib import Path

from scripts.rsi.evaluation import improve_manual as learning
from scripts.rsi.evaluation.framework_history import digest, read

READY = "READY.json"


def panels(batch):
    result = {}
    for name in learning.COLLECTIONS:
        path = batch / f"{name}.json"
        learning.check(
            path.is_file() and not path.is_symlink() and path.stat().st_size <= 2_000_000,
            "missing, linked or oversized question panel",
        )
        result[name] = read(path)
    return result


def manifest(data, corpus):
    return {"protocol": learning.PROTOCOL, "corpus": corpus, "panels": {k: digest(v) for k, v in data.items()}}


def seal(batch):
    learning.check(batch.is_dir() and not batch.is_symlink(), "invalid batch")
    data = panels(batch)
    _, corpus, anchors = learning.inputs()
    learning.validate_panels(data, anchors, set())
    receipt = manifest(data, corpus)
    learning.atomic(batch / READY, receipt)
    return receipt


def drain(inbox, state, rounds):
    """Each published receipt is consumed at most once, even after a restart."""
    learning.check(inbox.is_dir() and not inbox.is_symlink(), "invalid inbox")
    _, corpus, _ = learning.inputs()
    with learning.lock(state):
        events = learning.history(state, corpus)
        reservations = {digest(r["panels"]): r["sha256"] for r in events if r["action"] == "reserve"}
        completed = {r["ticket"] for r in events if r["action"] == "review"}
        # Repair a crash after committing a decision but before projecting active.json.
        if events:
            learning.publish(state, events, corpus)
    consumed = []
    skipped = 0
    incomplete = []
    for batch in sorted(inbox.iterdir()):
        if not batch.is_dir() or batch.is_symlink():
            continue
        path = batch / READY
        if not path.exists():
            continue
        learning.check(path.is_file() and not path.is_symlink() and path.stat().st_size <= 4096, "invalid receipt")
        data = panels(batch)
        receipt = manifest(data, corpus)
        learning.check(read(path) == receipt, "sealed batch or manual changed")
        key = digest(receipt["panels"])
        if key in reservations:
            skipped += 1
            if reservations[key] not in completed:
                incomplete.append(reservations[key])
            continue
        outcome = learning.learn(state, data, rounds)
        reservations[key] = outcome["ticket"]
        completed.add(outcome["ticket"])
        consumed.append(outcome)
    return {"processed": consumed, "skipped": skipped, "interrupted": incomplete}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="op", required=True)
    actions.add_parser("seal").add_argument("batch", type=Path)
    run = actions.add_parser("run")
    run.add_argument("inbox", type=Path)
    run.add_argument("--state", type=Path, required=True)
    run.add_argument("--rounds", type=int, choices=range(1, 17), default=8)
    run.add_argument("--watch-seconds", type=int, default=0, help="Wait between scans. Zero scans once.")
    args = parser.parse_args()
    try:
        if args.op == "seal":
            print(json.dumps(seal(args.batch), sort_keys=True))
            return 0
        if args.watch_seconds and args.watch_seconds < 10:
            parser.error("watch interval must be zero or at least ten seconds")
        while True:
            try:
                report = drain(args.inbox, args.state.resolve(), args.rounds)
            except learning.StateBusy:
                if not args.watch_seconds:
                    raise
                time.sleep(args.watch_seconds)
                continue
            if report["processed"] or report["interrupted"] or not args.watch_seconds:
                print(json.dumps(report, sort_keys=True), flush=True)
            if report["interrupted"] or not args.watch_seconds:
                return int(bool(report["interrupted"]))
            time.sleep(args.watch_seconds)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
