"""Second reader for article decisions, journal chains, contributors and role assignment."""
from collections import Counter, defaultdict
from datetime import date
from hashlib import sha256
from itertools import groupby
import json
import re

from deposit_service import need
from verify_journals import _parts, _serials


def digest(s):
    return sha256(s.encode()).hexdigest()


def key(field, value):
    return digest(json.dumps(["deposit-coverage", field, value], separators=(",", ":"))+"\n")


def names(item):
    original, aliases = [], []
    for value in item.get("author", []):
        family = (value.get("family") or "").strip().replace(",", " ")
        first = (value.get("given") or "").strip().replace(",", " ")
        label = family+" "+first
        if not _parts(label):
            label = (value.get("name") or "").strip().replace(",", " ")
        if not _parts(label):
            continue
        original.append(label)
        aliases.append(family+" "+"".join(v[:1] for v in _parts(first)) if _parts(family) else label)

    def codes(entries):
        return {digest("name|"+" ".join(_parts(token))) for token in entries}
    return original, codes(original), codes(aliases)


def inspect(result, span, item, clean, tags):
    doi = item["DOI"].strip().casefold()
    fields = [s.strip() for s in item.get("title", [])]
    titles = list(map(clean, fields))
    ids = {"w"+digest(doi)}
    for s in fields+titles+[""]:
        ids.update(tags(s, [doi], []))
    journals = {"j"+" ".join(_parts(v)) for v in item.get("container-title", []) if _parts(v)}
    codes = set().union(*(_serials(v) for v in item.get("ISSN", [])))
    year_parts = (item.get("published") or {}).get("date-parts")
    calendar = ""
    try:
        (y, m, d), = year_parts
        if all(type(x) is int for x in (y, m, d)):
            calendar = date(y, m, d).isoformat()
    except (TypeError, ValueError, OverflowError):
        pass
    low, high = [date.fromisoformat(v) for v in span]
    org = (item.get("member") or "").strip()
    _, people, alias = names(item)
    prefix, separator, end = doi.partition("/")
    head = prefix.removeprefix("10.")
    checks = []
    if not (head != prefix and head.isascii() and head.isdigit() and 4 <= len(head) <= 9 and
            separator and end and all(not ch.isspace() for ch in end)):
        checks.append("identity")
    if not calendar or not low <= date.fromisoformat(calendar) <= high:
        checks.append("date")
    blocked = set(("retraction retracted retractions withdrawal withdrawn withdrawing corrected correction "
                   "corrections erratum errata corrigendum corrigenda").split())
    if blocked.intersection(word for t in titles for word in _parts(t)):
        checks.append("notice")
    if not titles or not {"protein", "proteins"}.intersection(_parts(titles[0])):
        checks.append("topic")
    if not people:
        checks.append("byline")
    if not journals or not codes:
        checks.append("journal")
    if not (org.isascii() and org.isdigit() and not org.startswith("0")):
        checks.append("member")
    need(doi == result.number and calendar == result.day and ids == result.keys)
    need(people == result.people and alias == result.initials and result.venues == (journals | codes))
    need(org == result.member and result.flags == tuple(checks))


def graph(records):
    neighbors = defaultdict(set)
    for entry in records:
        for v in entry.venues:
            neighbors[v] |= entry.venues
    labels = {}
    for place in sorted(neighbors):
        if place not in labels:
            todo = [place]
            while todo:
                node = todo.pop()
                if node not in labels:
                    labels[node] = place
                    todo.extend(neighbors[node])
    return labels


def recount(rows, old, used, index, flags, flow):
    connection = graph([*old, *rows])
    seen_before = set(map(connection.__getitem__, used))
    aliases = defaultdict(set)
    mapped = defaultdict(set)
    for i, item in enumerate(rows):
        for name in item.keys:
            aliases[name].add(i)
    for origin, inventory in index.items():
        for name in inventory.intersection(aliases):
            for i in aliases[name]:
                mapped[i].add(origin)
    repeats = {i for found in aliases.values() if len(found) > 1 for i in found}
    candidate = defaultdict(list)
    verdict = {}
    for i, item in enumerate(rows):
        verdict[i] = row = list(item.flags)
        if i in repeats:
            row.append("duplicate")
        hits = mapped[i].copy()
        for label in ("probes", "med_articles"):
            if label in hits:
                hits.remove(label)
                row.append(label)
        if hits:
            row.append("earlier")
        if item.venues:
            venue = connection[min(item.venues)]
            if venue in seen_before:
                row.append("med_journal")
            if not row:
                candidate[venue].append(i)
    kept = {}
    for group, ids in candidate.items():
        if len({rows[i].member for i in ids}) != 1:
            for i in ids:
                verdict[i].append("mixed_member")
        else:
            kept[group] = [rows[i] for i in ids]
    need(list(verdict.values()) == flags)
    count = Counter(v[0] if v else "eligible" for v in verdict.values())
    need(count == Counter(flow["first"]) and sum(count.values()) == flow["assessed"])
    need(Counter(x for v in mapped.values() for x in v) == Counter(flow["sources"]))
    need(Counter(x for v in verdict.values() for x in v) == Counter(flow["detected"]))
    need(len(candidate)-len(kept) == flow["mixed_groups"] and len(seen_before) == flow["linked_to_med"])
    return kept


def confirm(groups, prior, assignment, counts):
    short, repeat = 0, 0
    eligible = []
    for g, works in groups.items():
        sort = sorted(works, key=lambda t: (t.day, key("work", t.number)))
        unique = [next(v) for d, v in groupby(sort, lambda item: item.day)]
        n = len(unique)
        if n < 8:
            short += 1
            continue
        selected = [unique[odd*n//16] for odd in range(1, 16, 2)]
        name_ids = {v for t in selected[:4] for v in t.people}
        if any(name_ids & t.people for t in selected[4:]):
            repeat += 1
            continue
        eligible.append((key("role", g), g, selected))
    fitting = set()
    cases = set()
    deposited = {"fit": [], "assessment": []}
    expected = {"fit": [], "assessment": []}
    for j, (_, venue, window) in enumerate(sorted(eligible), 1):
        role = "fit" if j*3 <= len(eligible) else "assessment"
        names_here = {v for item in window for v in item.people}
        overlap = role != "fit" and bool(fitting & names_here)
        if role == "fit":
            fitting |= names_here
        member = key("member", window[-1].member)
        deposited[role].append(member)
        papers = [key("work", w.number) for w in window]
        need(cases.isdisjoint(papers))
        cases.update(papers)
        expected[role].append({"works": papers, "group": key("venue", venue), "own": False, "member": member,
                               "previous": overlap, "med": any(w.initials & prior for w in window)})
    need(expected == assignment and short == counts["short"] and repeat == counts["repeated_byline"])
    need(len(groups) == counts["groups"] == short+repeat+len(eligible))
    need(len(cases) == counts["articles"] == 8*len(eligible))
    need(counts["sizes"] == {k: len(v) for k, v in expected.items()})
    missing = [k for k, minimum in (("fit", 32), ("assessment", 64)) if len(deposited[k]) < minimum]
    need(missing == counts["missing"] and counts["sufficient"] == (not missing))
    firms = Counter(deposited["assessment"])
    need(len(firms) == counts["distinct_members"] and max(firms.values(), default=0) == counts["largest"])
    need(len(set(firms) & set(deposited["fit"])) == counts["members_in_fit"])
    flags = Counter((r["med"], r["previous"]) for r in expected["assessment"])
    need(counts["neither"] == flags[False, False])
    need(counts["med_overlap"] == flags[True, False]+flags[True, True])
    need(counts["fit_overlap"] == flags[False, True]+flags[True, True])
