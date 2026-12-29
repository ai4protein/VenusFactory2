"""Identity-only eligibility. Publication text cannot affect the choice of panel."""

from collections import Counter, defaultdict
from dataclasses import dataclass
import gc
import json

import heading_history as history
import heading_sample as acquisition
import heading_projection as criteria
from identity import key
from transport import digest, need, pack


@dataclass(frozen=True, slots=True)
class Article:
    slot: int
    number: str
    year: int
    authors: tuple
    component: str

    @property
    def phase(self):
        return int(self.year >= criteria.BREAK)


def stream(book):
    """Serial passes over authenticated projections, without holding the XML or full frame."""
    n = 0
    for page in book:
        raw = acquisition.b.path(acquisition.DIRECTORY, page["part"]).read_bytes()
        need(digest(raw) == page["projection"])
        rows = json.loads(raw)
        need(len(rows) == page["summary"]["records"])
        for entry in rows:
            yield n, entry
            n += 1
        del raw, rows


def keys(row):
    i, pmcs, unicode_title, ascii_title, dois, _, _ = row
    yield "med", i
    for c in pmcs:
        yield "pmc", c
    if unicode_title:
        yield "unicode", unicode_title
    if ascii_title:
        yield "ascii", ascii_title
    for d, _ in dois:
        yield "doi", d


class Multiplicity:
    """Register all keys on provisionally admissible articles, then count any second source."""

    def __init__(self):
        self.holders = defaultdict(dict)
        self.taken = defaultdict(set)

    def add(self, slot, row):
        for field, value in keys(row):
            index = self.holders[field]
            match = index.setdefault(value, slot)
            if match != slot:
                self.taken[slot].add(field)
                self.taken[match].add(field)

    def scan(self, slot, row):
        for field, value in keys(row):
            first = self.holders[field].get(value)
            if first is not None and first != slot:
                self.taken[first].add(field)


def scheduled(row):
    i, pmcs, t, a, dois, v, (year, authors, _, _, title_key) = row
    need(len(pmcs) <= 1 and len(dois) <= 1)
    return dict(
        i=i,
        c=pmcs[0] if pmcs else "",
        t=t,
        ascii=a,
        d=dois[0][0] if dois else None,
        canonical=title_key,
        doi_tag=dois[0][1] if dois else None,
    )


def history_matches(members, old):
    """Direct historical checks use the compact witness set, before the heavier legacy lookup."""
    matches = defaultdict(set)
    for slot, r in members.items():
        for alias in history.namespaced(r):
            if history.compact(alias) in old:
                matches[slot].add(alias[0])
    return matches


def conflicts(views, tables, direct, multiple, past):
    counts, old_keys, known, broad, passing = Counter(), Counter(), Counter(), Counter(), set()
    for slot, v in views.items():
        bad = history.catalogue_hits(v, tables)
        old_keys.update(bad)
        known.update(direct.get(slot, ()))
        broad.update(multiple.get(slot, ()))
        if slot in multiple:
            state = "repeated"
        elif bad:
            state = "earlier_inventory"
        elif slot in direct:
            state = "earlier_citations_or_pilot"
        elif slot in past:
            state = "earlier_author"
        else:
            state = "admitted"
            passing.add(slot)
        counts[state] += 1
    need(sum(counts.values()) == len(views) and len(passing) == counts["admitted"])
    diagnostics = dict(
        ordered=counts,
        ambiguous_fields=broad,
        historical_fields=old_keys,
        linked_fields=known,
        author_matches=len(past),
    )
    return passing, diagnostics


def filter_frame(book, past):
    table = past.journals
    multiple = Multiplicity()
    views = {}
    seen = set()
    n = Counter()
    for slot, row in stream(book):
        n["records"] += 1
        table.add(row[5])
        if row[-1] is None:
            continue
        n["projected"] += 1
        if len(row[1]) > 1 or len(row[4]) > 1:
            n["ambiguous_aliases"] += 1
            continue
        n["unambiguous"] += 1
        views[slot] = scheduled(row)
        multiple.add(slot, row)
        if not past.authors.isdisjoint(row[-1][1]):
            seen.add(slot)
    need(n["records"] == sum(p["summary"]["records"] for p in book))
    need(n["projected"] == sum(p["summary"]["flow"].get("projected", 0) for p in book))
    need(n["unambiguous"] == len(views) == n["projected"] - n["ambiguous_aliases"])
    hits = history_matches(views, past.aliases)
    history_size = past.details
    past.aliases.clear()
    past.authors.clear()
    for slot, row in stream(book):
        multiple.scan(slot, row)
    multiple.holders.clear()
    gc.collect()
    tables = history.inventory(list(views.values()))
    admitted, extra = conflicts(views, tables, hits, multiple.taken, seen)
    del tables, multiple, seen, hits, views
    gc.collect()
    return table, admitted, dict(history=history_size, frame=n, **extra)


def labels(table, selected, book):
    members = defaultdict(list)
    indicators = {}
    all_ids = set()
    admissions = Counter()
    for slot, row in stream(book):
        if slot not in selected:
            continue
        i, _, _, _, _, v, (year, authors, _, _, _) = row
        label = table.label(v[0])
        for s in v[1]:
            need(table.root("s/" + s) == label)
        for t in v[2]:
            need(table.root("n/" + t) == label)
        need(i not in all_ids and authors and authors == sorted(set(authors)))
        all_ids.add(i)
        root = key(label)
        unit = Article(slot, i, year, tuple(authors), root)
        members[unit.phase, root].append(unit)
        admissions[unit.phase] += 1
        indicators.setdefault(root, sorted(table.labels[label]))
    need(len(all_ids) == sum(admissions.values()) == len(selected))
    available = [{j for (p, j), xs in members.items() if p == g and len(xs) >= 24} for g in (0, 1)]
    margin = dict(
        counts=[admissions[p] for p in (0, 1)],
        components=len(indicators),
        eligible=list(map(len, available)),
        shared=len(set.intersection(*available)),
    )
    return members, indicators, margin


def identity_book():
    summary = acquisition.report()
    need(pack(summary) == acquisition.SUMMARY.read_bytes())
    return acquisition.layout(acquisition.LEDGER, acquisition.DIRECTORY, True, True)


def process():
    book = identity_book()
    earlier = history.all_prior()
    before = history.audit_index(earlier.journals)
    table, selected, flow = filter_frame(book, earlier)
    members, indicators, margin = labels(table, selected, book)
    flow.update(older_scope=before, population=margin)
    need(pack(identity_book()) == pack(book))
    return members, indicators, flow
