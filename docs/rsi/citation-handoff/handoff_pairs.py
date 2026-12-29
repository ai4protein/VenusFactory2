"""Choose article pairs and query positions from identities alone. No callbacks to a model."""

from collections import Counter
import re

import handoff_population as _settings
from identity import key
from transport import digest, need, pack

SIZES = (8, 9)
MINIMUM = (36, 128)


def order(values, prefix):
    return sorted(values, key=lambda i: (key(prefix + str(i)), i))


def split(rows):
    """Assign only by schedule number, after all exclusions. No choice can use performance."""
    groups = [order([r["group"] for r in rows if r["phase"] == p], "handoff/role/") for p in (0, 1)]
    first, late = groups
    need(len(set(first + late)) == len(rows))
    if any(len(g) < n for g, n in zip(groups, MINIMUM, strict=True)):
        return None
    return dict(
        learn=[first[i : i + 4] for i in range(0, 16, 4)],
        assess=first[16:36],
        reserve=first[36:],
        support=[late[i : i + 6] for i in range(0, 24, 6)],
        target=late[24:],
    )


def donors(groups, components):
    """Prove that cyclic rotations have no self-matches on the final journal components."""
    active = [*groups["learn"], groups["assess"], *groups["support"], groups["target"]]
    cohort = [j for stage in [*active, groups["reserve"]] for j in stage]
    need(len(cohort) == len({components[j] for j in cohort}) == len(set(cohort)))
    mapping = []
    for stage in active:
        need(len(stage) >= 2)
        rows = list(zip(stage, stage[1:] + stage[:1], strict=True))
        need(all(components[j] != components[k] for j, k in rows))
        need(sorted(x for x, _ in rows) == sorted(y for _, y in rows))
        mapping.extend(rows)
    return mapping


def ordered_candidates(row, p, graph):
    order_ids = order(range(len(p.targets)), "handoff/context/" + row["i"] + "/")
    return [
        (idx, graph.root(p.targets[idx])) for idx in order_ids if not graph.flags(p.targets[idx])
    ]


def match(i, k, articles, papers, allowed, used):
    a, b = sorted((i, k), key=lambda slot: articles[slot]["date"])
    if articles[a]["date"] == articles[b]["date"]:
        return "same_date", None
    if papers[a].authors.intersection(papers[b].authors):
        return "coauthor", None
    touched, chosen = set(), []
    for slot, quota in zip((a, b), SIZES, strict=True):
        offsets = []
        for index, target in allowed[slot]:
            if target not in used and target not in touched:
                touched.add(target)
                offsets.append(index)
            if len(offsets) == quota:
                break
        if len(offsets) < quota:
            return ("few_early" if slot == a else "few_late"), None
        chosen.append([slot, offsets])
    need(len(touched) == sum(SIZES))
    return "paired", (chosen, touched)


def inspect_author_groups(registry, prior, used, i):
    entry = registry.papers.get(i)
    if entry is None:
        return "no_projection"
    if len(entry.targets) < min(SIZES):
        return "small"
    if i in registry.shadowed:
        return "citing_collision"
    if not entry.authors.isdisjoint(prior):
        return "past_author"
    if not entry.authors.isdisjoint(used):
        return "shared_author"
    return "available"


def choose(schedule, registry, prior_authors):
    members, held, authors, works = [], set(), set(), set()
    graph, papers = registry.graph, registry.papers
    by = [
        dict(journals=Counter(), papers=Counter(), pairs=Counter(), year=Counter()) for _ in (0, 1)
    ]
    accepted_components = set()
    for j, (phase, slots) in schedule.groups.items():
        stats = by[phase]
        if j in registry.excluded:
            stats["journals"]["linked_journal"] += 1
            stats["papers"]["linked_journal"] += len(slots)
            continue
        label = registry.components[j]
        need(label and label not in accepted_components)
        statuses = {i: inspect_author_groups(registry, prior_authors, authors, i) for i in slots}
        stats["papers"].update(statuses.values())
        allowed = {
            i: ordered_candidates(schedule.articles[i], papers[i], graph)
            for i in slots
            if statuses[i] == "available"
        }
        waiting = []
        selection = None
        for i in allowed:
            for k in waiting:
                status, selection = match(i, k, schedule.articles, papers, allowed, works)
                stats["pairs"][status] += 1
                if selection is not None:
                    break
            if selection is not None:
                break
            waiting.append(i)
        if selection is None:
            stats["journals"]["insufficient_papers" if len(allowed) < 2 else "no_pair"] += 1
            continue
        records, reserved = selection
        need(works.isdisjoint(reserved))
        works.update(reserved)
        accepted_components.add(label)
        publishers = []
        for index, offsets in records:
            article = papers[index]
            need(article.authors.isdisjoint(prior_authors | authors) and index not in held)
            need(len(set(offsets)) == len(offsets))
            authors.update(article.authors)
            held.add(index)
            publishers.append(article.publisher)
            year = schedule.articles[index]["date"][:4]
            need(int(year) in _settings.YEARS and phase == int(year > "2021"))
            stats["year"][year] += 1
        members.append(dict(group=j, phase=phase, papers=records, publishers=publishers))
        stats["journals"]["selected"] += 1

    sizes = [sum(r["phase"] == p for r in members) for p in (0, 1)]
    for phase, stats in enumerate(by):
        indices = [ids for p, ids in schedule.groups.values() if p == phase]
        need(sum(stats["journals"].values()) == len(indices))
        need(sum(stats["papers"].values()) == sum(map(len, indices)))
        need(stats["pairs"]["paired"] == sizes[phase] == stats["journals"]["selected"])
        need(sum(stats["year"].values()) == 2 * sizes[phase])
    need(len(held) == 2 * len(members) and len(accepted_components) == len(members))
    need(len(works) == sum(SIZES) * len(members) and all(graph.flags(w) == 0 for w in works))
    need(not authors.intersection(prior_authors))
    allocation = split(members)
    pairs = donors(allocation, registry.components) if allocation is not None else []
    return dict(
        counts=sizes,
        ready=bool(allocation),
        membership=members,
        groups=allocation,
        flow=by,
        linkage=registry.tables,
        assignment=digest(pack(pairs)),
        donor_count=len(pairs),
        retained=dict(
            authors=len(authors),
            sources=len(held),
            targets=len(works),
            distinct_journals=len(accepted_components),
            author_overlap=0,
            work_overlap=0,
        ),
    )


def public(report, schedule, receipts):
    """Check all disclosed indices, margins and rotations without the private alias graph."""
    labels = {j: (p, ids) for j, p, ids in schedule["plan"]["groups"]}
    selected = report["membership"]
    ids = [r["group"] for r in selected]
    need(sorted(set(ids)) == ids and all(i in labels for i in ids))
    used = set()
    for row in selected:
        p, slots = labels[row["group"]]
        need(row["phase"] == p and len(row["papers"]) == len(row["publishers"]) == 2)
        for (slot, offsets), quota in zip(row["papers"], SIZES, strict=True):
            need(type(slot) is int and slot in slots and slot not in used)
            used.add(slot)
            receipt = receipts[slot]
            need(receipt.get("reason") == "saved")
            need(len(set(offsets)) == len(offsets) == quota)
            need(all(type(v) is int and 0 <= v < receipt["contexts"] for v in offsets))
        need(all(k is None or re.fullmatch("[a-f0-9]{64}", k) for k in row["publishers"]))
    estimated = split(selected)
    need(pack(estimated) == pack(report["groups"]) and report["ready"] is bool(estimated))
    if estimated:
        pairs = donors(estimated, {j: j for j in ids})
    else:
        pairs = []
    need(report["assignment"] == digest(pack(pairs)) and report["donor_count"] == len(pairs))
    need(report["counts"] == [sum(row["phase"] == i for row in selected) for i in (0, 1)])
    need(report["retained"]["targets"] == len(ids) * sum(SIZES))
    need(report["retained"]["distinct_journals"] == len(ids))
    need(report["retained"]["sources"] == len(used))
    need(report["retained"]["author_overlap"] == report["retained"]["work_overlap"] == 0)
    for p, flow in zip((0, 1), report["flow"], strict=True):
        groups = [v for ph, v in labels.values() if ph == p]
        need(sum(flow["journals"].values()) == len(groups))
        need(sum(flow["papers"].values()) == sum(map(len, groups)))
        need(flow["journals"].get("selected", 0) == report["counts"][p])
        need(flow["pairs"].get("paired", 0) == report["counts"][p])
        need(sum(flow["year"].values()) == 2 * report["counts"][p])
    return estimated
