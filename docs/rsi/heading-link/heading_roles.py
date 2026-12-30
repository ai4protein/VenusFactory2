"""An outcome-free allocation of journal components, article panels and teaching waves."""

from collections import Counter
from itertools import zip_longest

import heading_screen as screen
from identity import key
from transport import digest, need, pack

MINIMUM = (200, 128)
LIMIT = (200, 320)
SIZE = 12
ANCHORS = (8, 9)


def order(xs, purpose, field=lambda v: v):
    return sorted(xs, key=lambda v: (key("heading/" + purpose + "/" + field(v)), field(v)))


def attempt(options, used):
    selected = []
    names = set()
    skipped = Counter()
    for row in order(options, "sample", lambda a: a.number):
        if not used.isdisjoint(row.authors):
            skipped["prior_component"] += 1
            continue
        if not names.isdisjoint(row.authors):
            skipped["within_component"] += 1
            continue
        selected.append(row)
        names.update(row.authors)
        if len(selected) == 2 * SIZE:
            break
    if len(selected) < 2 * SIZE:
        return None, skipped
    return (selected, names), skipped


def panels(rows):
    need(len(rows) == 2 * SIZE)
    chrono = sorted(order(rows, "time", lambda r: r.number), key=lambda r: r.year)
    early, late = chrono[:SIZE], chrono[SIZE:]
    need(max(r.year for r in early) <= min(r.year for r in late))
    return [order(group, "query", lambda r: r.number) for group in (early, late)]


def preference(counts):
    if counts[0] >= MINIMUM[0] and counts[1] >= MINIMUM[1]:
        return (1, 0)
    if counts[0] * MINIMUM[1] <= counts[1] * MINIMUM[0]:
        return (0, 1)
    return (1, 0)


def assign(members):
    candidates = [
        {g for (p, g), v in members.items() if p == phase and len(v) >= 2 * SIZE}
        for phase in (0, 1)
    ]
    total = candidates[0] | candidates[1]
    shared = candidates[0] & candidates[1]
    book, used, remaining = {}, set(), set(total)
    counts = [0, 0]
    flow = Counter()
    activity = [Counter(), Counter()]
    bypass = [Counter(), Counter()]

    def choose(g, stages):
        need(g in remaining and g not in book)
        remaining.remove(g)
        tried = False
        for p in stages:
            need(g in candidates[p])
            if counts[p] >= LIMIT[p]:
                activity[p]["full"] += 1
                continue
            tried = True
            answer, skipped = attempt(members[p, g], used)
            bypass[p].update(skipped)
            if answer is None:
                activity[p]["short"] += 1
                continue
            chosen, names = answer
            need(used.isdisjoint(names))
            need(all(r.component == g and r.phase == p for r in chosen))
            need(len(names) == sum(len(r.authors) for r in chosen))
            used.update(names)
            book[g] = (p, panels(chosen))
            counts[p] += 1
            activity[p]["selected"] += 1
            flow["selected"] += 1
            return
        flow["insufficient" if tried else "unused"] += 1

    lists = [order(c - shared, "exclusive") for c in candidates]
    for pair in zip_longest(*lists):
        for p, g in enumerate(pair):
            if g is not None:
                choose(g, (p,))
    for g in order(shared, "shared"):
        choose(g, preference(counts))
    need(not remaining and sum(flow.values()) == len(total))
    need(len(book) == sum(counts) == flow["selected"])
    stats = dict(
        counts=counts,
        candidates=list(map(len, candidates)),
        shared=len(shared),
        disposition=flow,
        attempts=activity,
        skipped=bypass,
        signatures=len(used),
    )
    return book, stats


def group_sizes(sizes):
    n, m = sizes
    need(all(type(s) is int and 0 <= s <= cap for s, cap in zip(sizes, LIMIT, strict=True)))
    if n < MINIMUM[0] or m < MINIMUM[1]:
        return None

    def teaching(i):
        return dict(
            learn=[list(range(j, j + 4)) for j in range(i, i + 16, 4)],
            assess=list(range(i + 16, i + 36)),
        )

    stages = [teaching(20 + 36 * i) for i in range(5)]
    return dict(
        fit=list(range(20)),
        waves=stages[:4],
        fifth=stages[4],
        support=[list(range(j, j + 6)) for j in range(n, n + 24, 6)],
        target=list(range(n + 24, n + m)),
    )


def ordered(book):
    first, later = (order([g for g in book if book[g][0] == p], "role") for p in (0, 1))
    return first + later


def rotations(groups, n):
    if groups is None:
        return []
    batches = []
    for w in (*groups["waves"], groups["fifth"]):
        batches.extend(w["learn"])
        batches.append(w["assess"])
    batches.extend(groups["support"])
    batches.append(groups["target"])
    cycle = []
    for row in batches:
        need(len(row) > 1 and len(set(row)) == len(row))
        cycle.extend(zip(row, row[1:] + row[:1], strict=True))
    need(sorted(groups["fit"] + [a for a, b in cycle]) == list(range(n)))
    need(sorted(groups["fit"] + [b for a, b in cycle]) == list(range(n)))
    need(all(a != b for a, b in cycle))
    return cycle


def audit(book, stats, indicators):
    used, names, med, origins = set(), set(), set(), set()
    counts = [0, 0]
    within_year = Counter()
    prior = [Counter(), Counter()]
    pos = []
    for label in ordered(book):
        p, parts = book[label]
        need(p in (0, 1) and label not in origins)
        origins.add(label)
        counts[p] += 1
        prior[p].update(indicators[label])
        left, right = parts
        need(len(left) == len(right) == SIZE)
        a, b = max(r.year for r in left), min(r.year for r in right)
        need(a <= b)
        within_year["tied" if a == b else "separated"] += 1
        for row in (*left, *right):
            need(row.slot not in used and row.number not in med)
            need(row.year >= screen.criteria.FIRST and row.year <= screen.criteria.LAST)
            need(
                row.component == label
                and p == row.phase
                and row.authors
                and names.isdisjoint(row.authors)
            )
            used.add(row.slot)
            med.add(row.number)
            names.update(row.authors)
        need(parts == panels([*left, *right]))
        pos.append(dict(phase=p, panels=[[r.slot for r in group] for group in parts]))
    need(counts == stats["counts"] and len(names) == stats["signatures"])
    need(len(pos) == len(origins) == sum(counts))
    need(len(med) == len(used) == 2 * SIZE * len(pos))
    groups = group_sizes(counts)
    mapping = rotations(groups, len(pos))
    return dict(
        positions=pos,
        groups=groups,
        counts=counts,
        ready=groups is not None,
        signatures=len(names),
        boundaries=within_year,
        historical_journals=prior,
        selected_articles=len(med),
        query_capacity=len(pos) * sum(ANCHORS),
        rotation=digest(pack(mapping)),
        assignments=len(mapping),
    )
