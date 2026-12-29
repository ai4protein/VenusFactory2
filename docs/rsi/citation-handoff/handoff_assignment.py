"""Bind the pairing program and verify its projection without opening any citation positions."""

import json
import os
from pathlib import Path
import sys

import handoff_aliases as aliases
import handoff_pairs as pairs
import handoff_collect as articles
import handoff_years as calendar
import handoff_projection as projected
import history_guard as history
from handoff_population import ROOT
from legacy import offline
import projection
from transport import digest, need, pack, write

BINDING = ROOT / "pairing.lock"
OUTPUT = ROOT / "pairs.json"
CODE = (
    "PAIRING.md",
    "LINKAGE.md",
    "TRANSFER.md",
    "YEARS.md",
    "handoff_aliases.py",
    "handoff_pairs.py",
    "handoff_assignment.py",
    "test_handoff_aliases.py",
    "test_handoff_pairs.py",
)


def protected(event, args):
    offline(event, args)
    if event == "open" and isinstance(args[0], (str, bytes, os.PathLike)):
        path = Path(os.fsdecode(args[0])).absolute()
        if any(path.is_relative_to(d) for d in (projected.SEALS, projection.ANSWERS)):
            raise PermissionError("position files are sealed")


def pin():
    manifest = json.loads(articles.LOCK.read_bytes())
    need(manifest["method"] == articles.sources())
    need(pack(manifest) == articles.LOCK.read_bytes())
    articles.layout(manifest)
    return dict(
        schedule=digest(pack(manifest)),
        inclusion=articles.selection.seal(),
        code={k: digest((ROOT / k).read_bytes()) for k in CODE},
    )


def seal():
    payload = pack(pin())
    need(not BINDING.is_symlink() and BINDING.read_bytes() == payload)
    return digest(payload)


def load(path=OUTPUT):
    value = json.loads(path.read_bytes())
    need(path.read_bytes() == pack(value) and not path.is_symlink())
    return value


def public():
    plan = load(articles.LOCK)
    metadata, receipts = articles.public(plan)
    need(pack(metadata) == articles.OUTPUT.read_bytes())
    report = load()
    need(report["protocol"] == seal() and report["articles"] == digest(pack(metadata)))
    pairs.public(report, plan, receipts)
    return report


def ready():
    report = public()
    need(
        report["ready"] is True
        and all(n >= k for n, k in zip(report["counts"], pairs.MINIMUM, strict=True))
    )
    return report


def select(save=False):
    start = seal()
    if save:
        need(not OUTPUT.exists() and not OUTPUT.is_symlink())
    receipts = articles.run(verify_private=True)
    schedule, plan = articles.plan()
    need(pack(plan) == articles.LOCK.read_bytes())
    old = history.rebuild()
    need(old.audit == load(articles.selection.SUMMARY)["history"])
    current = calendar.check(False)
    catalog = aliases.register(old, current, schedule, receipts)
    report = pairs.choose(schedule, catalog, old.authors)
    report.update(protocol=start, articles=digest(articles.OUTPUT.read_bytes()))
    pairs.public(report, plan, receipts)
    need(start == seal())
    if save:
        write(OUTPUT, report)
    need(pack(report) == pack(public()))
    for k in ("counts", "ready", "flow", "linkage", "retained"):
        print(k, report[k])


if __name__ == "__main__":
    sys.addaudithook(protected)
    args = sys.argv[1:]
    if args == ["--freeze"]:
        need(not BINDING.exists() and not OUTPUT.exists())
        write(BINDING, pin())
        print("pair assignment", seal())
    elif args in (["--select"], ["--check"]):
        select(args == ["--select"])
    elif args == ["--public"]:
        rep = public()
        print(rep["counts"], rep["ready"])
    else:
        raise SystemExit("Use --freeze, --select, --check or --public")
