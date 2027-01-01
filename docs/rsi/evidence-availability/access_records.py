"""Map a citation to eligibility, article aliases and journal keys, without its outcomes."""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date
import re
import unicodedata as ud

from availability import need, order, sha

REASONS = ("identity", "date", "article", "notice", "topic", "byline", "journal",
           "flags", "duplicate", "probe", "calendar", "preprints", "earlier")
SUPPLEMENT = ("fit", "wave1", "wave2", "wave3", "wave4", "supplements")
TEXT = ("fit_text", "text")
ROLES = (*SUPPLEMENT, *TEXT)
MINIMUM = dict(zip(ROLES, (32, 16, 16, 16, 16, 64, 32, 64), strict=True))
NOTICE = frozenset(("withdrawn", "withdrawal", "withdrawing", "retracted", "retraction",
                    "retractions", "corrected", "correction", "corrections", "erratum",
                    "errata", "corrigendum", "corrigenda"))
CODES = re.compile(r"(?<![a-zA-Z0-9])([0-9]{4})-?([0-9]{3}[0-9xX])(?![a-zA-Z0-9])")


def words(value):
    return re.findall(r"[^\W_]+", ud.normalize("NFKC", value).casefold())


def identifiers(value):
    valid = set()
    for left, right in CODES.findall(value):
        code = (left+right).upper()
        total = sum((8-i)*int(ch) for i, ch in enumerate(code[:7]))
        if code != "00000000" and (total+(10 if code[-1] == "X" else int(code[-1]))) % 11 == 0:
            valid.add("i"+code)
    return valid


def field(row, key):
    value = row.get(key)
    need(value is None or type(value) is str, "unexpected metadata field")
    return (value or "").strip()


def bylines(value):
    """Heuristic sensitivity keys. A name string need not correspond to one person."""
    return frozenset(sha(("name|"+" ".join(t)).encode("utf8")) for token in value.split(",")
                     if (t := words(token)))


def with_aliases(row, body, tags):
    number = field(row, "id")
    need(bool(re.fullmatch(r"[1-9][0-9]{0,10}", number)))
    numbers = {n for n in (number, field(row, "pmid")) if re.fullmatch(r"[1-9][0-9]{0,10}", n)}
    doi = field(row, "doi")
    pmc = field(row, "pmcid").upper()
    links = row.get("fullTextIdList") or {}
    need(type(links) is dict)
    extra = links.get("fullTextId") or []
    need(type(extra) is list and all(type(x) is str for x in extra))
    archive = {v.upper() for v in extra if v.upper().startswith("PMC")}
    mismatch = bool(pmc and extra and pmc not in archive)
    if pmc:
        archive.add(pmc)
    malformed = any(not re.fullmatch("PMC[1-9][0-9]*", v) for v in archive)
    fault = (mismatch or malformed or len(archive) > 1 or row.get("pmid") != number
             or len(numbers) != 1 or row.get("source") != "MED")
    keys = tags(body, [doi] if doi else [], sorted(numbers), sorted(archive))
    keys.update(tags(field(row, "title"), [], []))
    if doi:
        keys.add("w"+sha(doi.casefold().encode("utf-8")))
    need(keys and all(re.fullmatch(r"[rdptaw][a-f0-9]{64}", s) for s in keys))
    return tuple(sorted(numbers)), frozenset(keys), fault


@dataclass(frozen=True, slots=True)
class Entry:
    number: str
    numbers: tuple[str, ...]
    day: str
    keys: frozenset[str]
    venues: frozenset[str]
    people: frozenset[str]
    flags: tuple[str, ...]


def project(row, span, clean, tags):
    value = clean(field(row, "title"))
    tokens = set(words(value))
    numbers, keys, fault = with_aliases(row, value, tags)
    day = field(row, "firstPublicationDate")
    try:
        valid = date.fromisoformat(day).isoformat() == day and span[0] <= day <= span[1]
    except ValueError:
        valid = False
    types = {" ".join(words(t)) for t in field(row, "pubType").split(";")}
    notice = not NOTICE.isdisjoint(tokens.union(*[set(t.split()) for t in types]))
    people = bylines(field(row, "authorString"))
    codes = identifiers(field(row, "journalIssn"))
    title = " ".join(words(field(row, "journalTitle")))
    journal = bool(title and codes)
    if title:
        codes.add("j"+title)
    validity = {"identity": not fault, "date": valid, "article": "journal article" in types,
                "notice": not notice, "topic": bool(tokens.intersection(("protein", "proteins"))),
                "byline": bool(people), "journal": journal,
                "flags": all(row.get(k) in ("Y", "N") for k in ("inEPMC", "hasSuppl"))}
    errors = tuple(k for k in REASONS[:8] if not validity[k])
    return Entry(row["id"], numbers, day, keys, frozenset(codes), people, errors)


def components(rows):
    """Link every usable journal alias, including bridges on excluded papers."""
    parent = {}

    def root(x):
        parent.setdefault(x, x)
        while x != parent[x]:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for row in rows:
        places = sorted({root(v) for v in row.venues})
        for v in places[1:]:
            parent[v] = places[0]
    return {v: root(v) for v in parent}


def classify(rows, history):
    need(set(history) >= {"probe", "calendar", "preprints"} and len(history) == 17)
    need(set(history).isdisjoint({"earlier", "duplicate"}))
    count = Counter(k for row in rows for k in row.keys)
    groups = components(rows)
    selected = defaultdict(list)
    first, all_hits, counts = Counter(), Counter(), Counter()
    labels = []
    for r in rows:
        flags = list(r.flags)
        if any(count[k] > 1 for k in r.keys):
            flags.append("duplicate")
        observed = {src for src, pool in history.items() if not r.keys.isdisjoint(pool)}
        counts.update(observed)
        flags.extend(k for k in REASONS[9:12] if k in observed)
        if observed.difference(REASONS[9:12]):
            flags.append("earlier")
        if not flags:
            venue, = {groups[k] for k in r.venues}
            selected[venue].append(r)
        labels.append(tuple(flags))
        first[flags[0] if flags else "eligible"] += 1
        all_hits.update(flags)
    need(sum(first.values()) == len(rows))
    need(sum(map(len, selected.values())) == first["eligible"])
    report = dict(studied=len(rows), journal_components=len(set(groups.values())),
                  sources={k: counts[k] for k in history}, affected={k: all_hits[k] for k in REASONS},
                  first={k: first[k] for k in (*REASONS, "eligible")})
    return selected, labels, report


def distinct(entries):
    return len({r.day for r in entries})


def separate(groups):
    """Reserve the text task using citation identities and dates alone."""
    good = sorted((v for v, rows in groups.items() if distinct(rows) >= 8), key=lambda v: order("task", v))
    reserved = good[::4]
    others = set(good).difference(reserved)
    return set(reserved), others


def panel(articles):
    winners = {}
    for row in articles:
        k = row.day
        if k not in winners or order("paper", row.number) < order("paper", winners[k].number):
            winners[k] = row
    n = len(winners)
    need(n >= 8)
    days = sorted(winners)
    return tuple(winners[days[(2*j+1)*n//16]] for j in range(8))


def assign(groups, reserved, others, full):
    need((reserved, others) == separate(groups))
    need(full <= {r.number for key in others for r in groups[key]})
    valid = {k: [r for r in groups[k] if r.number in full] for k in others}
    roster = {k: [] for k in ROLES}
    for name, group, available in (("text", reserved, groups), ("supplements", others, valid)):
        places = sorted((v for v in group if distinct(available[v]) >= 8), key=lambda v: order("role-"+name, v))
        n = len(places)
        for i, place in enumerate(places):
            if name == "text":
                role = TEXT[int(i >= n//3)]
            else:
                role = SUPPLEMENT[sum(i >= (n*k)//10 for k in range(2, 7))]
            roster[role].append((place, panel(available[place])))
    sizes = {k: len(roster[k]) for k in ROLES}
    missing = [r for r in ROLES if sizes[r] < MINIMUM[r]]
    used = [v for group in roster.values() for v, _ in group]
    numbers = [r.number for group in roster.values() for _, rows in group for r in rows]
    need(len(used) == len(set(used)) == sum(sizes.values()))
    need(len(numbers) == len(set(numbers)) == 8*len(used))
    need(sum(sizes[k] for k in TEXT) == len(reserved))
    counts = dict(eligible_articles=sum(map(len, groups.values())), eligible_journals=len(groups),
                  short=len(groups)-len(reserved)-len(others), reserved=len(reserved),
                  candidate_journals=len(others), candidate_articles=sum(len(groups[k]) for k in others),
                  hosted_articles=len(full), short_after_condition=len(others)-sum(sizes[k] for k in SUPPLEMENT),
                  sizes=sizes, journals=len(used), articles=len(numbers), minimum=MINIMUM, missing=missing,
                  sufficient=not missing)
    return roster, counts


def export(roster):
    """Store hashed assignments outside the repository. No flag, author or article strings."""
    data, summary = {}, {}
    learned = set().union(*(r.people for k in ROLES if k not in ("text", "supplements")
                           for _, rows in roster[k] for r in rows))
    for role in ROLES:
        data[role] = []
        users = Counter()
        for venue, panel_rows in roster[role]:
            group = order("journal", venue)
            left = set().union(*(r.people for r in panel_rows[:4]))
            right = set().union(*(r.people for r in panel_rows[4:]))
            overlap = not left.isdisjoint(right)
            earlier = role in ("text", "supplements") and not learned.isdisjoint(left | right)
            users["linked_to_own_support"] += overlap
            users["linked_to_development"] += earlier
            users["no_match"] += not (overlap or earlier)
            data[role].append(dict(group=group, works=[order("entry", r.number) for r in panel_rows],
                                   own=overlap, previous=earlier))
        summary[role] = {key: users[key] for key in ("linked_to_own_support", "linked_to_development", "no_match")}
    return data, summary
