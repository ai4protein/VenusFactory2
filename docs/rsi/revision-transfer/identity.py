"""Work-level identity and prior contact. This module does not calculate revision flags."""
from __future__ import annotations

from collections import Counter, defaultdict, deque
from datetime import date
import re

from source import SUBJECTS, require


def aliases(record):
    keys = set(record["titles"]) | set(record["ids"])
    require(keys and all(re.fullmatch("[tdar][0-9a-f]{64}", k) for k in keys))
    return keys


def components(mapping):
    """Partition by any shared key, including links through ineligible records."""
    parent = {k: k for k in mapping}
    def root(k):
        while parent[k] != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k
    owner = {}
    for k, keys in mapping.items():
        for token in keys:
            peer = owner.setdefault(token, k)
            a, b = sorted((root(k), root(peer)))
            parent[b] = a
    out = defaultdict(set)
    for k in mapping:
        out[root(k)].add(k)
    return frozenset(frozenset(members) for members in out.values())


def traverse(mapping):
    """Cross-check connected components by following shared-key neighbours."""
    links = defaultdict(set)
    for item, tags in mapping.items():
        for tag in tags:
            links[tag].add(item)
    unseen = set(mapping)
    result = set()
    while unseen:
        group = set()
        todo = deque([unseen.pop()])
        while todo:
            i = todo.popleft()
            group.add(i)
            for tag in mapping[i]:
                others = links.pop(tag, set()).intersection(unseen)
                todo.extend(others)
                unseen.difference_update(others)
        result.add(frozenset(group))
    return frozenset(result)


def gather(feeds):
    """Use a single key across the two feeds. Reject ambiguous pagination."""
    data = defaultdict(dict)
    keys = defaultdict(set)
    for subject, item in feeds:
        require(subject in SUBJECTS)
        key, num = item["work"], item["version"]
        require(re.fullmatch("[0-9a-f]{64}", key) and type(num) is int and 1 <= num <= 999)
        require(num not in data[key], "duplicate version key")
        require((num == 1) == (item["first"] is not None))
        row = item["first"]
        if row is not None:
            require(len(row) == 4 and all(type(v) is int and v >= 0 for v in row))
            require(max(row[2:]) <= 1)
        data[key][num] = (subject, date.fromisoformat(item["date"]), row)
        keys[key].update(aliases(item))
    require(data.keys() == keys.keys())
    return dict(data), dict(keys)


def reason(versions):
    if 1 not in versions:
        return "no_first"
    _, start, first = versions[1]
    if not (start.year == 2019 or date(2023, 1, 1) <= start <= date(2026, 6, 30)):
        return "outside"
    t, a, in_title, in_scope = first
    if min(t, a) <= 0:
        return "incomplete"
    if not (in_title or in_scope):
        return "off_topic"
    dates = [versions[k][1] for k in sorted(versions)]
    if dates != sorted(dates):
        return "reversed_dates"
    return "candidate"


def screen(data, keys, sources, repeated=frozenset()):
    require(set(data) == set(keys) and data and sources and repeated <= set(data))
    partition = components(keys)
    require(partition == traverse(keys))
    links = defaultdict(set)
    for key, tags in keys.items():
        for tag in tags:
            links[tag].add(key)
    unions = set()
    direct = set()
    counts = {}
    for label, terms in sorted(sources.items()):
        hit = set()
        for term in terms:
            hit.update(links.get(term, ()))
        require(hit == {w for w, tags in keys.items() if not tags.isdisjoint(terms)})
        counts[label] = len(hit)
        direct.update(hit)
        unions.update(terms.intersection(links))
    status = {k: reason(rows) for k, rows in data.items()}
    candidates = {k for k in keys if status[k] == "candidate"}
    prior, multiple, flagged, keep = set(), set(), set(), set()
    for part in partition:
        relevant = part.intersection(candidates)
        if relevant:
            if not direct.isdisjoint(part):
                prior.update(relevant)
            if len(relevant) > 1:
                multiple.update(relevant)
            if not repeated.isdisjoint(part):
                flagged.update(relevant)
            if len(relevant) == 1 and direct.isdisjoint(part) and repeated.isdisjoint(part):
                keep.update(relevant)
    # Reconstruct the excluded neighbourhood without using the component labels.
    neighbours = set(repeated)
    todo = list(repeated)
    seen_aliases = set()
    while todo:
        for tag in keys[todo.pop()] - seen_aliases:
            seen_aliases.add(tag)
            todo.extend(links[tag] - neighbours)
            neighbours.update(links[tag])
    require(flagged == candidates & neighbours)
    additional = flagged - prior - multiple
    require(keep == candidates - prior - multiple - neighbours)
    require(all(unions.isdisjoint(keys[w]) for w in keep))
    report = dict(works=len(data), components=len(partition), direct=len(direct),
                  statuses=dict(Counter(status.values())), hits=counts,
                  eligible=len(candidates), linked=len(prior), ambiguous=len(multiple),
                  both=len(prior & multiple), repeat_component=len(flagged),
                  excluded_for_repeat=len(additional), retained=len(keep))
    require(len(keep) == len(candidates)-len(prior | multiple)-len(additional))
    return keep, report
