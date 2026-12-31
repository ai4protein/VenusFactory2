"""Repeat the registered allocation over the larger range of publication positions."""
import sys

import assignment as previous
import capacity as c
import pooled_screen as screen
import extend_records as source
from assignment import PHASES, ROSTER, choose, place, plain, read
from calendar_counts import ROOT, digest, need, pack, write

LOCK = ROOT/"pooled_assignment.lock"
CAPACITY = ROOT/"pooled_capacity.json"
SIZES = (120, 100, 80, 60, 40)
SOURCES = (*previous.FILES, "assignment.lock", "EXPANSION.md", "extension.lock",
           "pooled_screen.lock", "pooled_assignment.py", "test_pooled_assignment.py")


def fingerprint():
    need(read(previous.LOCK) == previous.fingerprint())
    return dict(files={name: digest(plain(ROOT/name).read_bytes()) for name in SOURCES},
                sizes=list(SIZES), width=list(c.DIMENSIONS), stages=list(PHASES), boundary=c.SPLIT,
                salt=c.SALT, maximum=c.LIMIT, slots=source.N)


def check(groups):
    keys = set()
    slots = set()
    for key, seen, papers in groups:
        need(type(key) is str and key and key not in keys and type(seen) is bool and papers)
        keys.add(key)
        for slot, year, authors in papers:
            need(type(slot) is int and 0 <= slot < source.N and slot not in slots)
            need(type(year) is int and 2010 <= year <= 2019)
            need(authors and authors == sorted(set(authors)))
            need(all(type(name) is str and name for name in authors))
            slots.add(slot)
    return len(slots)


def measure(groups, report):
    need(check(groups) == report["flow"]["eligible"])
    options = []
    for width in c.DIMENSIONS:
        for number in SIZES:
            parts, skipped = c.sample(groups, width, number)
            options.append(dict(papers=width, requested=number, skipped=skipped,
                                counts=c.describe(parts, width)))
    return dict(program=digest((ROOT/"pooled_assignment.py").read_bytes()),
                eligibility=digest(pack(report)), salt=c.SALT, boundary=c.SPLIT,
                evaluation_max=c.LIMIT, alternatives=options)


def validate(rows, design):
    width, training = design["papers"], design["requested"]
    counts = design["counts"]
    n = counts["test"]["n"]
    need(width in c.DIMENSIONS and training == counts["teach"]["n"] and training in SIZES)
    need(1 <= n <= c.LIMIT and len(rows) == n+training)
    slots = set()
    for idx, item in enumerate(rows):
        need(set(item) == {"stage", "panels", "prior", "first", "split", "last"})
        need(item["stage"] == PHASES[min(idx//(training//5), 5)])
        need(type(item["prior"]) is bool and len(item["panels"]) == width//12)
        years = [item["first"], *item["split"], item["last"]]
        need(len(years) == 4 and all(type(y) is int and 2010 <= y <= 2019 for y in years))
        need(years == sorted(years) and all((y < c.SPLIT) == (idx < training) for y in years))
        for panel in item["panels"]:
            need(len(panel) == 12)
            for slot in panel:
                need(type(slot) is int and 0 <= slot < source.N and slot not in slots)
                slots.add(slot)
    need(len(slots) == len(rows)*width)
    for label, part in (("teach", rows[:training]), ("test", rows[training:])):
        need(sum(not item["prior"] for item in part) == counts[label]["outside"])
        need(sum(item["split"][0] < item["split"][1] for item in part) == counts[label]["strict_last"])


def allocate(groups, spec):
    idx, label = choose(spec["alternatives"])
    plan = spec["alternatives"][idx]
    chosen, skipped = c.sample(groups, plan["papers"], plan["requested"])
    need(skipped == plan["skipped"] and pack(c.describe(chosen, plan["papers"])) == pack(plan["counts"]))
    roster = place(chosen)
    validate(roster, plan)
    return dict(plan=digest(LOCK.read_bytes()), capacity=digest(pack(spec)), index=idx, mode=label,
                design=plan, rows=roster)


def public():
    need(read(LOCK) == fingerprint())
    spec, recorded = read(CAPACITY), read(ROSTER)
    idx, label = choose(spec["alternatives"])
    need(type(recorded["index"]) is int and recorded["index"] == idx and recorded["mode"] == label)
    need(recorded["plan"] == digest(LOCK.read_bytes()) and recorded["capacity"] == digest(pack(spec)))
    plan = spec["alternatives"][idx]
    need(pack(plan) == pack(recorded["design"]))
    validate(recorded["rows"], plan)
    return recorded


def main(args):
    screen.base.past.identity_only()
    if args == ["--plan"]:
        need(not any(p.exists() for p in (LOCK, CAPACITY, ROSTER, screen.REPORT)))
        write(LOCK, fingerprint())
        print("pooled assignment plan", digest(LOCK.read_bytes()))
        return
    need(len(args) == 2 and args[0] in ("--counts", "--check", "--assign", "--verify"))
    need(args[1] == digest(LOCK.read_bytes()) and read(LOCK) == fingerprint())
    groups, report = screen.inspect()
    info = measure(groups, report)
    if args[0] == "--counts":
        need(not CAPACITY.exists() and not ROSTER.exists())
        write(CAPACITY, info)
    need(pack(info) == CAPACITY.read_bytes())
    if args[0] in ("--counts", "--check"):
        for entry in info["alternatives"]:
            early, late = (entry["counts"][k] for k in ("teach", "test"))
            print(entry["papers"], entry["requested"], early["n"], late["n"],
                  late["outside"], late["strict_last"])
        print("pooled capacities", digest(pack(info)))
        return
    result = allocate(groups, info)
    if args[0] == "--assign":
        need(not ROSTER.exists())
        write(ROSTER, result)
    need(pack(public()) == pack(result))
    print("assigned", digest(pack(result)), result["mode"], result["design"])


if __name__ == "__main__":
    main(sys.argv[1:])
