"""Deterministic assignment of independent journals before any retrieval experiment."""
import json
from pathlib import Path
import re
import sys

import capacity as c
from calendar_counts import ROOT, digest, need, pack, write

LOCK = ROOT / "assignment.lock"
ROSTER = ROOT / "assignment.json"
FILES = ("CAPACITY.md", "capacity.py", "test_capacity.py", "ALLOCATION.md",
         "assignment.py", "test_assignment.py", "eligibility.lock")
PHASES = ("fit", "wave1", "wave2", "wave3", "wave4", "evaluate")


def plain(p):
    need(isinstance(p, Path) and p.is_absolute() and not p.is_symlink() and p.resolve() == p)
    return p


def read(p):
    data = plain(p).read_bytes()
    v = json.loads(data)
    need(pack(v) == data)
    return v


def fingerprint():
    return dict(files={s: digest(plain(ROOT/s).read_bytes()) for s in FILES},
                stages=list(PHASES), split=c.SPLIT, seed=c.SALT)


def choose(rows):
    sizes = (120, 100, 80, 60, 40)
    need([(r["papers"], r["requested"]) for r in rows] == [
        (n, k) for n in c.DIMENSIONS for k in sizes
    ])
    for label, minimum, terminal in (("primary", 60, 144), ("exploratory", 40, 96)):
        for i, row in enumerate(rows):
            available = row["counts"]
            if (available["teach"]["n"] == row["requested"] >= minimum
                    and available["test"]["n"] >= terminal):
                return i, label
    raise ValueError("insufficient distinct journal capacity")


def place(found):
    need(len(found["teach"]) % 5 == 0)
    k = len(found["teach"]) // 5
    early = sorted(found["teach"], key=lambda u: c.order("wave", u.key))
    late = sorted(found["test"], key=lambda u: c.order("endpoint", u.key))
    entries = []
    for idx, u in enumerate(early+late):
        stage = PHASES[min(idx // k, 5)]
        pairs = [(slot, y) for slot, y, _ in u.papers]
        positions = [s for s, _ in pairs]
        dates = [y for _, y in pairs]
        panels = [positions[n:n+12] for n in range(0, len(positions), 12)]
        entries.append(dict(stage=stage, prior=u.earlier, panels=panels,
                            first=dates[0], split=dates[-13:-11], last=dates[-1]))
    return entries


def check_rows(rows, train, test, width):
    need(width in c.DIMENSIONS and len(rows) == train + test and train % 5 == 0)
    used = set()
    for i, v in enumerate(rows):
        need(set(v) == {"stage", "prior", "panels", "first", "split", "last"})
        need(v["stage"] == PHASES[min(i // (train//5), 5)] and type(v["prior"]) is bool)
        need(len(v["panels"]) == width//12)
        dates = [v["first"], *v["split"], v["last"]]
        need(all(type(y) is int and 2010 <= y <= 2019 for y in dates))
        need(len(dates) == 4 and dates == sorted(dates))
        need(all((y < c.SPLIT) == (i < train) for y in dates))
        for part in v["panels"]:
            need(len(part) == 12)
            for slot in part:
                need(type(slot) is int and 0 <= slot < 2_520_000 and slot not in used)
                used.add(slot)
    need(len(used) == width*len(rows))


def make():
    data, report = c.screen.inspect()
    spec = c.measure(data, report)
    need(pack(spec) == plain(c.CAPACITY).read_bytes())
    index, label = choose(spec["alternatives"])
    decision = spec["alternatives"][index]
    width, count = decision["papers"], decision["requested"]
    found, skipped = c.sample(data, width, count)
    need(pack(c.describe(found, width)) == pack(decision["counts"]) and skipped == decision["skipped"])
    roster = place(found)
    check_rows(roster, count, len(found["test"]), width)
    return dict(plan=digest(LOCK.read_bytes()), capacity=digest(pack(spec)), index=index, mode=label,
                design=decision, rows=roster)


def public():
    need(read(LOCK) == fingerprint())
    spec = read(c.CAPACITY)
    stored = read(ROSTER)
    j, mode = choose(spec["alternatives"])
    need(type(stored["index"]) is int and stored["index"] == j and stored["mode"] == mode)
    need(stored["plan"] == digest(pack(fingerprint())) and stored["capacity"] == digest(pack(spec)))
    plan = spec["alternatives"][j]
    need(pack(plan) == pack(stored["design"]))
    late = plan["counts"]["test"]["n"]
    check_rows(stored["rows"], plan["requested"], late, plan["papers"])
    return stored


def main(args):
    c.screen.past.identity_only()
    if args == ["--plan"]:
        need(not ROSTER.exists() and not c.CAPACITY.exists() and not LOCK.exists())
        write(LOCK, fingerprint())
        print("assignment protocol", digest(LOCK.read_bytes()))
        return
    need(len(args) == 2 and args[0] in ("--assign", "--verify"))
    need(re.fullmatch("[a-f0-9]{64}", args[1]) and args[1] == digest(LOCK.read_bytes()))
    need(read(LOCK) == fingerprint())
    if args[0] == "--assign":
        need(not ROSTER.exists())
    out = make()
    if args[0] == "--assign":
        write(ROSTER, out)
    need(pack(out) == pack(public()))
    print("assignment", digest(pack(out)), out["mode"], out["design"])


if __name__ == "__main__":
    main(sys.argv[1:])
