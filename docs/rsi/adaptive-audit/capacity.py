"""Evaluate feasible designs using opaque journal and author keys, slots and dates."""
from collections import Counter
from dataclasses import dataclass
import sys

import screen_records as screen
from calendar_counts import ROOT, digest, need, pack, write

CAPACITY = ROOT / "capacity.json"
DIMENSIONS = (36, 24)
SPLIT = 2015
SALT = "journal-audit-22/selection-v1"
LIMIT = 384


@dataclass(frozen=True, slots=True)
class Unit:
    key: str
    earlier: bool
    papers: tuple


def order(role, value):
    return digest(pack([SALT, role, value]))


def check(groups):
    journals = set()
    slots = set()
    for key, seen, papers in groups:
        need(isinstance(key, str) and key and key not in journals and type(seen) is bool)
        journals.add(key)
        need(len(papers) > 0)
        for slot, year, authors in papers:
            need(type(slot) is int and slot not in slots and 0 <= slot < 2_520_000)
            need(type(year) is int and 2010 <= year <= 2019)
            need(authors and authors == sorted(set(authors)))
            need(all(isinstance(a, str) and a for a in authors))
            slots.add(slot)
    return len(slots)


def candidates(groups, width):
    parts = {"teach": [], "test": []}
    for key, seen, papers in groups:
        early = [p for p in papers if p[1] < SPLIT]
        late = [p for p in papers if p[1] >= SPLIT]
        for name, eligible in zip(parts, (early, late), strict=True):
            if len(eligible) < width:
                continue
            if name == "teach":
                rank = (len(late) >= width, not seen, order("teach", key))
            else:
                rank = (seen, order("test", key))
            parts[name].append((rank, Unit(key, seen, tuple(eligible))))
    return {role: iter(u for _, u in sorted(opts, key=lambda z: z[0])) for role, opts in parts.items()}


def assign(unit, excluded, width):
    used = set()
    chosen = []
    for slot, year, authors in sorted(unit.papers, key=lambda row: order("sample", row[0])):
        if used.isdisjoint(authors) and excluded.isdisjoint(authors):
            used.update(authors)
            chosen.append((slot, year, tuple(authors)))
            if len(chosen) == width:
                chosen.sort(key=lambda r: (r[1], order("date", r[0])))
                return Unit(unit.key, unit.earlier, tuple(chosen)), used
    return None


def sample(groups, width, limit, target=LIMIT):
    need(width in DIMENSIONS and limit >= 0 and target >= 0)
    queues = candidates(groups, width)
    found = {k: [] for k in queues}
    journals, authors = set(), set()
    breaks = Counter()
    caps = dict(teach=limit, test=target)
    while any(len(found[role]) < caps[role] for role in queues):
        old = len(journals)
        for role in ("test", "teach", "test"):
            if len(found[role]) == caps[role]:
                continue
            for unit in queues[role]:
                if unit.key in journals:
                    breaks[role+"_journal"] += 1
                    continue
                picked = assign(unit, authors, width)
                if not picked:
                    breaks[role+"_authors"] += 1
                    continue
                selected, used = picked
                journals.add(unit.key)
                authors.update(used)
                found[role].append(selected)
                break
        if len(journals) == old:
            break
    need(len(journals) == sum(map(len, found.values())))
    return found, dict(breaks)


def describe(found, width):
    table = {}
    authors, journals, slots = set(), set(), set()
    for role, selected in found.items():
        years = Counter()
        first, last, signatures = 0, 0, 0
        for unit in selected:
            need(unit.key not in journals and len(unit.papers) == width)
            journals.add(unit.key)
            dates = [p[1] for p in unit.papers]
            need(dates == sorted(dates))
            first += int(not unit.earlier)
            last += int(dates[-13] < dates[-12])
            for slot, year, names in unit.papers:
                need((year < SPLIT) == (role == "teach"))
                need(authors.isdisjoint(names) and slot not in slots)
                authors.update(names)
                slots.add(slot)
                signatures += len(names)
                years[str(year)] += 1
        table[role] = dict(n=len(selected), outside=first, strict_last=last,
                           signatures=signatures, years=years)
    need(len(slots) == width * len(journals))
    return table


def measure(groups, report):
    need(check(groups) == report["flow"]["eligible"])
    outcomes = []
    for width in DIMENSIONS:
        for limit in (120, 100, 80, 60, 40):
            found, skipped = sample(groups, width, limit)
            outcomes.append(dict(papers=width, requested=limit, skipped=skipped,
                                 counts=describe(found, width)))
    return dict(program=digest((ROOT / "capacity.py").read_bytes()),
                eligibility=digest(pack(report)), salt=SALT, boundary=SPLIT,
                evaluation_max=LIMIT, alternatives=outcomes)


if __name__ == "__main__":
    screen.past.identity_only()
    need(sys.argv[1:] in (["--counts"], ["--check"]))
    info = measure(*screen.inspect())
    if sys.argv[1] == "--counts":
        write(CAPACITY, info)
    need(pack(info) == CAPACITY.read_bytes())
    for item in info["alternatives"]:
        a, b = (item["counts"][k] for k in ("teach", "test"))
        print(item["papers"], item["requested"], a["n"], b["n"], b["outside"], b["strict_last"])
    print("capacity", digest(CAPACITY.read_bytes()))
