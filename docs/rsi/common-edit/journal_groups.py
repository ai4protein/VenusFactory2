"""Journal separation and capacity with no performance input."""
from collections import Counter, defaultdict
from fractions import Fraction

from abstract_metadata import order
from literature_http import need

TRAIN = {"fit": 15, "first": 24, "second": 24}
HOLD = ("keyword", "title")
ROLES = (*TRAIN, *HOLD)


def components(rows, previous):
    """Construct connected components on all present journal identifiers."""
    adjacency = defaultdict(set)
    for row in rows:
        labels = row["venues"]
        need(labels or row["reason"] != "eligible")
        if labels:
            for x in labels:
                adjacency[x].add(labels[0])
                adjacency[labels[0]].add(x)
    result, old = {}, set()
    earlier = set(previous)
    for root in sorted(adjacency):
        if root in result:
            continue
        queue = [root]
        part = set()
        while queue:
            current = queue.pop()
            if current not in part:
                part.add(current)
                queue.extend(adjacency[current] - part)
        need(part.isdisjoint(result))
        label = order("component", sorted(part))
        if not part.isdisjoint(earlier):
            old.add(label)
        result.update(dict.fromkeys(part, label))
    links = {r["key"]: result[r["venues"][0]] for r in rows if r["venues"]}
    return links, old


def pairing(rows, names):
    links, older = components(rows, names)
    groups = defaultdict(list)
    for record in rows:
        if record["reason"] == "eligible":
            groups[links[record["key"]]].append(record["key"])
    capped = unpaired = 0
    retained = {}
    for journal, keys in groups.items():
        keys = sorted(keys)
        need(len(set(keys)) == len(keys))
        candidates = list(zip(keys[::2], keys[1::2]))
        unpaired += len(keys) % 2
        capped += 2 * max(0, len(candidates) - 6)
        if candidates:
            retained[journal] = candidates[:6]
    total = sum(map(len, groups.values()))
    need(total == capped + unpaired + 2 * sum(map(len, retained.values())))
    return retained, older, dict(eligible=total, journals=len(groups), unpaired=unpaired, capped=capped,
                                 with_pairs=len(retained), earlier=len(set(retained) & older))


def assignment(groups, older):
    by_role = {key: [] for key in ROLES}
    skipped = Counter()
    order_groups = sorted(groups, key=lambda name: (name not in older, -len(groups[name]), order("assignment", name)))
    for name in order_groups:
        available = groups[name]
        need(0 < len(available) <= 6)
        if any(len(by_role[k]) < quota for k, quota in TRAIN.items()):
            role = min(TRAIN, key=lambda k: Fraction(len(by_role[k]), TRAIN[k]))
            keep = min(2, TRAIN[role] - len(by_role[role]), len(available))
            skipped["unused_teaching"] += len(available) - keep
        elif name in older:
            skipped["earlier"] += len(available)
            continue
        else:
            role = min(HOLD, key=lambda k: (len(by_role[k]), len({x["group"] for x in by_role[k]})))
            keep = len(available)
        need(keep > 0)
        for x, y in available[:keep]:
            by_role[role].append(dict(group=name, role=role, support=x, target=y, order=order("pair", x, y)))
    result = [item for k in ROLES for item in sorted(by_role[k], key=lambda x: x["order"])]
    need(len(result) + sum(skipped.values()) == sum(map(len, groups.values())))
    return result, dict(unused_teaching=skipped["unused_teaching"], prior_journal_pairs=skipped["earlier"])


def verify(episodes, people, authors, older):
    roles, seen, teaching = {}, set(), set()
    for row in episodes:
        group, role = row["group"], row["role"]
        need(role in ROLES and roles.setdefault(group, role) == role)
        need(role in TRAIN or group not in older)
        for k in ("support", "target"):
            item = row[k]
            need(item not in seen and people[item])
            seen.add(item)
            if role in TRAIN:
                teaching.update(people[item])
    ref = set(authors)
    output, details, failures = [], {}, []
    for role in ROLES:
        batches = [e for e in episodes if e["role"] == role]
        journals = Counter(row["group"] for row in batches)
        need(max(journals.values(), default=0) <= (2 if role in TRAIN else 6))
        keep, flags = Counter(), Counter()
        for e in batches:
            left, right = (set(people[e[k]]) for k in ("support", "target"))
            pair = left | right
            earlier = not pair.isdisjoint(ref)
            local = role in HOLD and not pair.isdisjoint(teaching)
            flags["shared_pair"] += int(not left.isdisjoint(right))
            flags["prior_authors"] += int(earlier)
            flags["learning_authors"] += int(local)
            omit = role in HOLD and (earlier or local)
            if not omit:
                keep[e["group"]] += 1
            output.append(dict(e, omit=omit))
        n, j = len(batches), len(journals)
        if role in TRAIN:
            if n != TRAIN[role] or j < (TRAIN[role] + 1) // 2:
                failures.append(role + "_teaching")
        else:
            if n < 48 or j < 24:
                failures.append(role + "_primary")
            if sum(keep.values()) < 24 or len(keep) < 12:
                failures.append(role + "_sensitivity")
        details[role] = dict(pairs=n, journals=j, retained=sum(keep.values()), retained_journals=len(keep),
                             shared_pair=flags["shared_pair"], prior_authors=flags["prior_authors"],
                             learning_authors=flags["learning_authors"])
    need(len(output) == len(episodes) and len(seen) == 2 * len(episodes))
    return output, dict(roles=details, pairs=len(episodes), journals=len(roles), unmet=failures,
                        capacity=not failures)


def allocate(rows, old):
    need(len(rows) == len({r["key"] for r in rows}))
    groups, older, counts = pairing(rows, old["venues"])
    assignments, skipped = assignment(groups, older)
    people = {r["key"]: r["people"] for r in rows}
    blocks, status = verify(assignments, people, old["people"], older)
    used = {q for x in blocks for q in (x["support"], x["target"])}
    keys = [k for row in rows if row["key"] in used for k in row["keys"]]
    need(len(keys) == len(set(keys)))
    need(counts["eligible"] == counts["capped"] + counts["unpaired"] + 2 * (len(blocks) + sum(skipped.values())))
    return blocks, dict(pairing=counts, discarded=skipped, **status)
