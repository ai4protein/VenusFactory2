"""Exclude all earlier panels, authors and repeated identities before any ranking."""

from collections import defaultdict, Counter
from dataclasses import dataclass
import gc

import journal_source as src
from journal_source import screens as previous
from identity import key
from transport import need, pack

h = previous.history
prior = previous.original
SEQUENCE = (
    "ambiguous_aliases",
    "assigned",
    "citation_author",
    "linkage_author",
    "citation_or_pilot",
    "repeated",
    "earlier_inventory",
    "admitted",
)


@dataclass(frozen=True, slots=True)
class Article:
    slot: int
    number: str
    year: int
    authors: tuple
    component: str

    @property
    def phase(self):
        return int(self.year >= src.YEAR)


def recover(frame, history, occupied):
    """The journal graph includes every obtainable alias, even from ineligible rows."""
    table = history.journals
    names = [set(), set()]
    counts = Counter()
    seen = set()
    rows = 0
    for slot, row in src.stream(frame):
        rows += 1
        roles = ()
        if slot in occupied:
            period = int(slot >= src.SIZES[0])
            authors = row[-1][1]
            need(slot not in seen and authors and authors == sorted(set(authors)))
            need(names[period].isdisjoint(authors))
            names[period].update(authors)
            counts[period] += 1
            seen.add(slot)
            roles = ("old_role", ("first_role", "second_role")[period])
        table.add(row[5], roles)
    need(rows == sum(src.SIZES) and seen == occupied)
    need(tuple(counts[i] for i in range(2)) == src.WORKS)
    need(tuple(map(len, names)) == src.NAMES and names[0].isdisjoint(names[1]))
    return names[0] | names[1]


def candidates(frame, history, occupied, names):
    mult = prior.Multiplicity()
    views = {}
    ordered = Counter()
    profile = Counter()
    observed = Counter()
    for slot, row in src.stream(frame):
        profile["records"] += 1
        if row[-1] is None:
            continue
        profile["projected"] += 1
        if len(row[1]) > 1 or len(row[4]) > 1:
            ordered["ambiguous_aliases"] += 1
            continue
        authors = row[-1][1]
        hit = not history.authors.isdisjoint(authors)
        linked = not names.isdisjoint(authors)
        if hit:
            observed["citation_author"] += 1
        if linked:
            observed["linkage_author"] += 1
        if slot in occupied:
            need(linked)
            ordered["assigned"] += 1
        elif hit:
            ordered["citation_author"] += 1
        elif linked:
            ordered["linkage_author"] += 1
        else:
            info = prior.scheduled(row)
            if any(h.compact(k) in history.aliases for k in h.namespaced(info)):
                ordered["citation_or_pilot"] += 1
            else:
                views[slot] = info
                mult.add(slot, row)
    need(ordered["assigned"] == len(occupied))
    need(profile["projected"] == sum(ordered.values()) + len(views))
    return views, mult, dict(frame=profile, ordered=ordered, author_matches=observed)


def distinct(frame, views, mult, flow):
    for slot, row in src.stream(frame):
        mult.scan(slot, row)
    mult.holders.clear()
    gc.collect()
    index = h.inventory(list(views.values()))
    selected = set()
    duplicate = Counter()
    archived = Counter()
    for slot, info in views.items():
        fields = mult.taken.get(slot)
        earlier = h.catalogue_hits(info, index)
        if fields:
            duplicate.update(fields)
        if earlier:
            archived.update(set(earlier))
        if fields:
            cause = "repeated"
        elif earlier:
            cause = "earlier_inventory"
        else:
            cause = "admitted"
            selected.add(slot)
        flow["ordered"][cause] += 1
    flow.update(repeated_fields=duplicate, older_fields=archived, before_duplicates=len(views))
    need(sum(flow["ordered"].values()) == flow["frame"]["projected"])
    return selected


def labels(table, selected, book):
    members = defaultdict(list)
    indicators = {}
    all_ids = set()
    admissions = Counter()
    for slot, row in src.stream(book):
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


def process():
    frame = src.identity_book()
    existing = h.all_prior()
    linked = h.audit_index(existing.journals)
    occupied = src.selected()
    names = recover(frame, existing, occupied)
    views, mult, flow = candidates(frame, existing, occupied, names)
    flow.update(
        history=existing.details,
        older_scope=linked,
        signatures=len(names),
        citations=len(existing.authors),
        combined_names=len(existing.authors | names),
    )
    existing.aliases.clear()
    existing.authors.clear()
    del names
    gc.collect()
    selected = distinct(frame, views, mult, flow)
    need(selected.isdisjoint(occupied))
    del views, mult
    gc.collect()
    members, indicators, pop = labels(existing.journals, selected, frame)
    flow["population"] = pop
    flow["historical_components"] = [
        {
            flag: sum(flag in indicators[g] for a, g in members if a == p)
            for flag in ("old_role", "first_role", "second_role")
        }
        for p in (0, 1)
    ]
    need(pack(src.identity_book()) == pack(frame))
    return members, indicators, flow
