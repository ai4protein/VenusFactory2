"""Select citation identities and dates without reading the link field."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date
from itertools import chain
import re

from deposit_service import need, order, sha
import access_records as old
from access_records import field, identifiers, words

LOCAL = ("identity", "date", "notice", "topic", "byline", "journal", "member")
FILTERS = (*LOCAL, "duplicate", "probes", "med_articles", "earlier", "med_journal", "mixed_member")
MINIMUM = dict(fit=32, assessment=64)


@dataclass(frozen=True, slots=True)
class Record:
    number: str
    day: str
    keys: frozenset
    venues: frozenset
    people: frozenset
    initials: frozenset
    member: str
    flags: tuple
    numbers: tuple = ()


def strings(row, key):
    fields = row.get(key, [])
    need(type(fields) is list and all(type(v) is str for v in fields))
    return [x.strip() for x in fields]


def contributor_strings(row):
    people = row.get("author", [])
    need(type(people) is list)
    full, short = [], []
    for obj in people:
        need(type(obj) is dict)
        family, given = field(obj, "family"), field(obj, "given")
        combined = (family + " " + given).strip()
        name = combined if words(combined) else field(obj, "name")
        if not words(name):
            continue
        full.append(name.replace(",", " "))
        if words(family):
            short.append(family.replace(",", " ")+" "+"".join(w[0] for w in words(given)))
        else:
            short.append(full[-1])
    return ", ".join(full), ", ".join(short)


def projection(row, span, cleaner, tags):
    doi = row["DOI"].strip().casefold()
    keys = set(tags("", [doi], ()))
    keys.add("w"+sha(doi.encode("utf8")))
    raw = strings(row, "title")
    titles = [cleaner(t) for t in raw]
    for v in raw+titles:
        keys.update(tags(v, (), ()))
    known = all(t not in old.NOTICE for title in titles for t in words(title))
    hit = bool(titles and set(words(titles[0])) & {"protein", "proteins"})
    parts = row.get("published", {}).get("date-parts")
    day = ""
    if (isinstance(parts, list) and len(parts) == 1 and type(parts[0]) is list and
            len(parts[0]) == 3 and all(type(i) is int for i in parts[0])):
        try:
            day = date(*parts[0]).isoformat()
        except (ValueError, OverflowError):
            pass
    valid = set(identifiers(" ".join(strings(row, "ISSN"))))
    titles = {"j"+" ".join(p) for t in strings(row, "container-title") if (p := words(t))}
    people, short = contributor_strings(row)
    member = field(row, "member")
    passed = (bool(re.fullmatch(r"10\.[0-9]{4,9}/\S+", doi)), span[0] <= day <= span[1],
              known, hit, bool(people), bool(valid and titles), bool(re.fullmatch(r"[1-9][0-9]*", member)))
    flags = tuple(k for k, status in zip(LOCAL, passed, strict=True) if not status)
    return Record(doi, day, frozenset(keys), frozenset(valid | titles), old.bylines(people),
                  old.bylines(short), member, flags)


def label(rows, index, previous, used):
    need(set(index) >= {"probes", "med_articles"} and len(index) == 19)
    total = Counter(v for r in rows for v in r.keys)
    linked = old.components(chain(previous, rows))
    retired = {linked[key] for key in used}
    by_group = defaultdict(set)
    reasons, hits, affected = [], Counter(), Counter()
    for r in rows:
        flags = list(r.flags)
        if any(total[v] > 1 for v in r.keys):
            flags.append("duplicate")
        contacts = {k for k, values in index.items() if not r.keys.isdisjoint(values)}
        hits.update(contacts)
        flags.extend(k for k in ("probes", "med_articles") if k in contacts)
        if contacts - {"probes", "med_articles"}:
            flags.append("earlier")
        root = None
        if r.venues:
            root, = {linked[v] for v in r.venues}
        if root in retired:
            flags.append("med_journal")
        if not flags:
            need(root is not None)
            by_group[root].add(r.member)
        reasons.append((root, flags))
    first, groups = Counter(), defaultdict(list)
    for row, (root, flags) in zip(rows, reasons, strict=True):
        if not flags and len(by_group[root]) > 1:
            flags.append("mixed_member")
        if not flags:
            groups[root].append(row)
        first[flags[0] if flags else "eligible"] += 1
        affected.update(flags)
    flow = dict(assessed=len(rows), first={k: first[k] for k in (*FILTERS, "eligible")},
                detected={k: affected[k] for k in FILTERS}, sources={k: hits[k] for k in index},
                mixed_groups=sum(len(v) > 1 for v in by_group.values()), linked_to_med=len(retired))
    return groups, [flags for _, flags in reasons], flow


def choose(items):
    by_day = {}
    for row in sorted(items, key=lambda r: order("work", r.number)):
        by_day.setdefault(row.day, row)
    if len(by_day) < 8:
        return ()
    days = sorted(by_day)
    return tuple(by_day[days[(2*i+1)*len(days)//16]] for i in range(8))


def names(rows, attr="people"):
    return set().union(*(getattr(row, attr) for row in rows))


def assignment(groups, earlier):
    panels = []
    short, repeat = 0, 0
    for group in sorted(groups, key=lambda g: order("role", g)):
        rows = choose(groups[group])
        if not rows:
            short += 1
        elif not names(rows[:4]).isdisjoint(names(rows[4:])):
            repeat += 1
        else:
            panels.append((group, rows))
    fitted = len(panels)//3
    known = set().union(*(names(rows) for _, rows in panels[:fitted]))
    sample = dict(fit=[], assessment=[])
    members = dict(fit=set(), assessment=set())
    for i, (group, rows) in enumerate(panels):
        firm, = {r.member for r in rows}
        bucket = "fit" if i < fitted else "assessment"
        members[bucket].add(firm)
        sample[bucket].append(dict(group=order("venue", group), member=order("member", firm),
                                   works=[order("work", r.number) for r in rows], own=False,
                                   previous=bucket == "assessment" and not names(rows).isdisjoint(known),
                                   med=not names(rows, "initials").isdisjoint(earlier)))
    engaged = sample["assessment"]
    sizes = {k: len(v) for k, v in sample.items()}
    failures = [k for k in MINIMUM if sizes[k] < MINIMUM[k]]
    firms = Counter(r["member"] for r in engaged)
    summary = dict(groups=len(groups), short=short, repeated_byline=repeat,
                   minimum=MINIMUM, sizes=sizes, articles=8*sum(sizes.values()), missing=failures,
                   sufficient=not failures, distinct_members=len(firms), largest=max(firms.values(), default=0),
                   members_in_fit=len(members["fit"] & members["assessment"]),
                   fit_overlap=sum(row["previous"] for row in engaged),
                   med_overlap=sum(row["med"] for row in engaged),
                   neither=sum(not row["med"] and not row["previous"] for row in engaged))
    return sample, summary
