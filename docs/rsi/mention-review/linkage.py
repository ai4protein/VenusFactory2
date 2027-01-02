"""Check article identity components twice. Never inspect the annotation payload."""
from __future__ import annotations

from collections import Counter, defaultdict
from hashlib import sha256
import json
import re

from acquire import need, encoded
from records import examples

OLD = {"additional", "additional_intake", "calendar", "catalogue", "citation_articles",
       "citation_frame", "citation_pilot", "citation_references", "common_edit",
       "crossref_articles", "crossref_probes", "elife", "expanded", "first_input",
       "identities", "matched", "med_articles", "preprints", "previous_intake",
       "probe", "scifact", "second_input", "web", "window", "revision_transfer"}


def digest(blob):
    return sha256(blob).hexdigest()


def identity(data):
    items = json.loads(data)
    need(type(items) is dict and items and encoded(items) == data)
    for code, group in items.items():
        need(re.fullmatch(r"[0-9a-f]{64}", code) and isinstance(group, list))
        need(group and group == sorted(set(group)))
        need(all(re.fullmatch(r"[tdar][0-9a-f]{64}", x) for x in group))
    return items


def intersect(query, old):
    need(set(old) == OLD)
    keys = identity(query)
    all_tags = set().union(*keys.values())
    selected = {}
    for name, inventory in old.items():
        need(type(inventory) is set)
        tags = sorted(all_tags.intersection(inventory))
        projection = set(tags)
        need(all(inventory.isdisjoint(v) == projection.isdisjoint(v) for v in keys.values()))
        selected[name] = tags
    return encoded(dict(query=digest(query), hits=selected))


def union(keys):
    parent = {k: k for k in keys}

    def root(k):
        while parent[k] != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k

    owners = {}
    for k, tags in keys.items():
        for tag in tags:
            a, b = root(k), root(owners.setdefault(tag, k))
            parent[max(a, b)] = min(a, b)
    by_root = defaultdict(list)
    for k in keys:
        by_root[root(k)].append(k)
    return sorted(tuple(sorted(v)) for v in by_root.values())


def traversal(keys):
    neighbors = defaultdict(set)
    for i in keys:
        for elem in keys[i]:
            neighbors[elem].add(i)
    groups, todo = [], set(keys)
    while todo:
        queue = [todo.pop()]
        connected = set(queue)
        while queue:
            for label in keys[queue.pop()]:
                found = neighbors[label] & todo
                connected.update(found)
                todo.difference_update(found)
                queue.extend(sorted(found))
        groups.append(tuple(sorted(connected)))
    return sorted(groups)


def screen(query, match):
    history = json.loads(match)
    keys = identity(query)
    all_tags = set().union(*keys.values())
    need(encoded(history) == match and set(history) == {"query", "hits"})
    need(history["query"] == digest(query) and set(history["hits"]) == OLD)
    hits = {}
    for name, tags in history["hits"].items():
        need(tags == sorted(set(tags)) and set(tags) <= all_tags)
        hits[name] = set(tags)
    hits["public_examples"] = examples()
    clusters = union(keys)
    need(clusters == traversal(keys), "Identity grouping")
    excluded, reasons, counts = {}, Counter(), Counter()
    linked = 0
    for cluster in clusters:
        words = set().union(*(keys[k] for k in cluster))
        touched = sorted(k for k, earlier in hits.items() if words & earlier)
        counts.update(touched)
        if len(cluster) > 1:
            linked += 1
        mask = ("shared" if len(cluster) > 1 else "single") + ("_old" if touched else "_new")
        reasons[mask] += len(cluster)
        if len(cluster) > 1 or touched:
            for name in cluster:
                excluded[name] = mask
    keep = set(keys)-set(excluded)
    bad = set().union(*hits.values())
    frequency = Counter(t for tags in keys.values() for t in tags)
    direct = {k for k, tags in keys.items() if all(frequency[v] == 1 and v not in bad for v in tags)}
    need(direct == keep and len(keep) == reasons["single_new"])
    return excluded, dict(query=digest(query), exchange=digest(match), articles=len(keys),
                          groups=len(clusters), repeated_groups=linked, reasons=dict(reasons),
                          matched_groups={name: counts[name] for name in sorted(hits)},
                          retained=len(keep), selection=digest(encoded(sorted(keep))))
