"""Reproduce the decision memory study from local numeric tables and saved receipts."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT/"docs/rsi/decision-memory"
CHECKS = ("evaluate_memory", "memory_forks", "memory_challenge", "memory_diagnostics",
          "memory_capacity", "check_memory", "check_memory_forks", "withdrawal", "check_withdrawal",
          "withdrawal_gate")


def content(path, root):
    if not path.is_file() or path.resolve() != path.absolute() or not path.resolve().is_relative_to(root):
        raise ValueError(f"Expected a regular local file at {path.name}")
    return path.read_bytes().replace(b"\r\n", b"\n")


def ledger(folder, count):
    lock = json.loads(content(folder/"locked.json", folder))
    dispatch = content(folder/"dispatch.json", folder)
    slots = json.loads(dispatch)["slots"]
    if (len(slots) != count or len(set(slots)) != count or
            not all(re.fullmatch("[a-z0-9-]+", s) for s in slots) or
            set(slots) != set(lock["receipts"]) or sha256(dispatch).hexdigest() != lock["dispatch"]):
        raise ValueError("Schedule and receipt seal differ")
    if set(p.name for p in (folder/"calls").iterdir()) != {s+".json" for s in slots}:
        raise ValueError("Unexpected or unfinished request")
    for slot in slots:
        raw = content(folder/"calls"/(slot+".json"), folder)
        if sha256(raw).hexdigest() != lock["receipts"][slot]:
            raise ValueError(f"Changed receipt {slot}")
    return lock


def topic_inventory(folder):
    inventory = json.loads(content(folder/"inventory.json", folder))
    panel = json.loads(content(folder/"panel.json", folder))
    expected = inventory["retained_topics"]
    actual = [r["topic"] for r in panel["rows"]]
    if (inventory != panel["meta"] or len(expected) != inventory["topics"] or
            not all(type(x) is int and 110 <= x < 140 and x != 135 for x in actual) or
            sorted(set(actual)) != expected or actual != expected):
        raise ValueError("External topic order or eligibility changed")
    sizes = [inventory["pool_sizes"][str(x)] for x in actual]
    if (any(len(row) != 9 or min(row) < 20 for row in sizes) or
            sum(map(sum, sizes)) != inventory["candidates"]):
        raise ValueError("External coverage changed")


def preflight(base=BASE):
    panels = [ledger(base, 102), ledger(base/"forks", 48)]
    names = ("PROTOCOL.md", "challenge.md", "forks.md", "dispatch.json", "decisions.json",
             "inventory.json", "development.json", "transfer.json", "exclusions.json",
             "results.json", "diagnostics.json", "challenge.json", "capacity.json",
             "forks/decisions.json", "forks/results.json", "forks/dispatch.json")
    digests = {f: sha256(content(base/f, base)).hexdigest() for f in names}
    transfer = base.parent/"withdrawal-study"
    topic_inventory(transfer)
    provisional = {name: sha256(content(transfer/name, transfer)).hexdigest() for name in
                   ("frozen.json", "panel.json", "inventory.json", "results.json", "PROTOCOL.md",
                    "sources.md", "gate.json", "gate.md")}
    return panels, digests, provisional


def verify(name):
    if name not in CHECKS:
        raise ValueError("Unknown verifier")
    cmd = [sys.executable, "-E", "-X", "utf8", "-B", "-S", "-m", "scripts.evidence_lab."+name]
    result = subprocess.run(cmd, cwd=ROOT, capture_output=True)
    if result.returncode:
        raise RuntimeError(name+" failed\n"+result.stderr.decode(errors="replace")[-1600:])
    return name


def replay(workers):
    before = preflight()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for name in pool.map(verify, CHECKS):
            print("PASS", name, flush=True)
    if preflight() != before:
        raise ValueError("Evidence changed during verification")
    print("Verified 102 trajectory requests, 48 continuations and the independent withdrawal study offline.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--workers", type=int, default=1, choices=(1, 2, 3))
    replay(cli.parse_args().workers)
