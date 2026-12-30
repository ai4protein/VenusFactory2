"""Exclusions for the second linkage sample, reusing only the old identity fields."""

from collections import Counter, defaultdict
import gc
import json

import scale_sample as acquisition
import heading_history as history  # noqa: E402
import heading_screen as original  # noqa: E402
from heading_screen import Article, Multiplicity, history_matches, scheduled  # noqa: E402
from identity import key  # noqa: E402
from transport import digest, need, pack  # noqa: E402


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


def old_selection():
    previous = acquisition.OLD / "panels.json"
    data = previous.read_bytes()
    need(
        previous.resolve() == previous
        and digest(data) == "2e3ae9796b5364c28a40d87b16b363a1378330b1d9e170a3d2b84874c2d85e9b"
    )
    selected = json.loads(data)["selected"]
    occupied = {n for a in selected["positions"] for p in a["panels"] for n in p}
    need(len(occupied) == 12480 and selected["signatures"] == 65369)
    return occupied


def link(row, holders, matched):
    """Compare with the first registered holder. Other holders already fail duplication."""
    for field, token in original.keys(row):
        slot = holders.get(field, {}).get(token)
        if slot is not None:
            matched[slot].add(field)


def supplement(earlier, holders):
    selected = old_selection()
    found = set()
    signatures = set()
    over = defaultdict(set)
    frame = original.identity_book()
    count = 0
    for slot, row in original.stream(frame):
        count += 1
        link(row, holders, over)
        roles = ("heading_frame",)
        if slot in selected:
            found.add(slot)
            need(row[-1])
            signatures.update(row[-1][1])
            roles = ("heading_frame", "heading_selected")
        earlier.journals.add(row[5], roles)
    need(count == 2520000 and selected == found and len(signatures) == 65369)
    overlap = Counter(v for group in over.values() for v in group)
    return (
        over,
        signatures,
        dict(
            earlier_rows=count,
            selected=len(found),
            author_keys=len(signatures),
            first_holder_matches=len(over),
            first_holder_fields=overlap,
        ),
    )


def resolve(views, tables, direct, multiple, past, previous, prior_names):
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
        elif slot in previous:
            state = "previous_linkage"
        elif slot in past:
            state = "earlier_author"
        elif slot in prior_names:
            state = "previous_linkage_author"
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
        previous_name_matches=len(prior_names),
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
    previous, signatures, coverage = supplement(past, multiple.holders)
    prior_names = set()
    for slot, row in stream(book):
        multiple.scan(slot, row)
        if slot in views and not signatures.isdisjoint(row[-1][1]):
            prior_names.add(slot)
    multiple.holders.clear()
    gc.collect()
    tables = history.inventory(list(views.values()))
    admitted, extra = resolve(views, tables, hits, multiple.taken, seen, previous, prior_names)
    del tables, multiple, seen, hits, views
    gc.collect()
    return table, admitted, dict(history=history_size, first=coverage, frame=n, **extra)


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
    history_by_period = [
        {
            k: sum(k in indicators[g] for p, g in members if p == phase)
            for k in ("heading_frame", "heading_selected")
        }
        for phase in (0, 1)
    ]
    flow.update(older_scope=before, population=margin, historical_components=history_by_period)
    need(pack(identity_book()) == pack(book))
    return members, indicators, flow
