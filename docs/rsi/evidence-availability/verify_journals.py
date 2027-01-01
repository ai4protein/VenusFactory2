"""Second computation using an alias graph, ordered strata and a separate text reader."""
from collections import Counter, defaultdict
from datetime import date
from hashlib import sha256
from itertools import groupby
import json
import re
import unicodedata

from availability import need
from access_records import MINIMUM, REASONS, ROLES


def _digest(label, value):
    raw = json.dumps(["evidence-availability", label, value], separators=(",", ":"), ensure_ascii=True)
    return sha256((raw+"\n").encode("ascii")).hexdigest()


def _parts(s):
    t = unicodedata.normalize("NFKC", s).casefold()
    return ["".join(chars) for include, chars in groupby(t, key=str.isalnum) if include]


def _serials(s):
    codes = set()
    for found in re.finditer(r"(?=([0-9]{4}-?[0-9]{3}[xX0-9]))", s):
        i = found.start()
        j = i + len(found[1])
        if any(c.isascii() and c.isalnum() for c in s[max(0, i-1):i]+s[j:j+1]):
            continue
        digits = found[1].replace("-", "").upper()
        last = (-sum(int(d)*weight for d, weight in zip(digits[:7], range(8, 1, -1), strict=True))) % 11
        if digits[-1] == "0123456789X"[last] and any(ch != "0" for ch in digits):
            codes.add("i"+digits)
    return codes


def compare(entry, span, raw, cleaner, tag):
    def get(name):
        return (raw.get(name) or "").strip()

    number = raw["id"]
    numbers = {number}
    other = get("pmid")
    if re.fullmatch(r"[1-9][0-9]{0,10}", other):
        numbers.add(other)
    links = {v.upper() for v in ((raw.get("fullTextIdList") or {}).get("fullTextId") or [])}
    codes = {v for v in links if v.startswith("PMC")}
    single = get("pmcid").upper()
    if single:
        codes.add(single)
    sound = (number == raw.get("pmid") and raw["source"] == "MED" and len(codes) <= 1 and
             (not single or not links or single in links) and
             all(re.fullmatch(r"PMC[1-9][0-9]*", v) for v in codes))
    title = get("title")
    body = cleaner(title)
    alias = set()
    for text in (title, body):
        alias |= tag(text, [], [])
    for value in numbers:
        alias |= tag("", [], [value])
    for v in codes:
        alias |= tag("", [], [], [v])
    if doi := get("doi"):
        alias |= tag("", [doi], [])
        alias.add("w"+sha256(doi.casefold().encode()).hexdigest())
    try:
        calendar = get("firstPublicationDate")
        year, month, day = map(int, calendar.split("-"))
        on_day = date(year, month, day)
        timely = (str(on_day) == calendar and
                  date.fromisoformat(span[0]) <= on_day <= date.fromisoformat(span[1]))
    except (ValueError, OverflowError):
        timely = False
    kinds = [_parts(v) for v in get("pubType").split(";")]
    title_words = _parts(body)
    notes = ("retraction retracted retractions withdrawal withdrawn withdrawing corrected correction "
             "corrections erratum errata corrigendum corrigenda").split()
    flagged = bool(set(notes).intersection(title_words + [k for kind in kinds for k in kind]))
    names = {" ".join(_parts(v)) for v in get("authorString").split(",")}
    people = {sha256(("name|"+s).encode()).hexdigest() for s in names if s}
    serials = _serials(get("journalIssn"))
    journal = _parts(get("journalTitle"))
    linked = bool(serials and journal)
    if journal:
        serials.add("j"+" ".join(journal))
    tests = (sound, timely, ["journal", "article"] in kinds, not flagged,
             any(v in ("protein", "proteins") for v in title_words), bool(people), linked,
             raw.get("hasSuppl") in ("Y", "N") and raw.get("inEPMC") in ("Y", "N"))
    need(entry.number == number and set(entry.numbers) == numbers and entry.keys == alias)
    need(entry.venues == serials and entry.people == people and entry.day == calendar)
    need(entry.flags == tuple(k for k, valid in zip(REASONS[:8], tests, strict=True) if not valid))


def recount(rows, prior, labels, expected):
    neighbors = defaultdict(set)
    alias = defaultdict(set)
    for j, entry in enumerate(rows):
        for place in entry.venues:
            neighbors[place].update(entry.venues)
        for name in entry.keys:
            alias[name].add(j)
    roots = {}
    for key in sorted(neighbors):
        if key in roots:
            continue
        frontier = {key}
        while frontier:
            here = frontier.pop()
            if here in roots:
                continue
            roots[here] = key
            frontier.update(neighbors[here] - roots.keys())
    hits = defaultdict(set)
    affected = {}
    for src, tags in prior.items():
        indices = {i for name in tags for i in alias.get(name, ())}
        affected[src] = len(indices)
        for i in indices:
            hits[i].add(src if src in ("probe", "preprints", "calendar") else "earlier")
    for ids in alias.values():
        if len(ids) > 1:
            for i in ids:
                hits[i].add("duplicate")
    first, any_reasons = Counter(), Counter()
    good = defaultdict(list)
    for j, (entry, status) in enumerate(zip(rows, labels, strict=True)):
        reasons = hits[j] | set(entry.flags)
        need(status == tuple(k for k in REASONS if k in reasons))
        any_reasons.update(reasons)
        first[status[0] if status else "eligible"] += 1
        if not status:
            good[roots[min(entry.venues)]].append(entry)
    need(expected == dict(studied=len(rows), journal_components=len(set(roots.values())),
                          sources=affected, first={k: first[k] for k in (*REASONS, "eligible")},
                          affected={k: any_reasons[k] for k in REASONS}))
    return dict(good)


def days(rows):
    by = {}
    for r in sorted(rows, key=lambda e: _digest("paper", e.number), reverse=True):
        by[r.day] = r
    return [by[k] for k in sorted(by)]


def split(groups):
    names = sorted((v for v, records in groups.items() if len(days(records)) >= 8),
                   key=lambda k: _digest("task", k))
    return ({k for i, k in enumerate(names) if (i % 4 == 0)},
            {k for i, k in enumerate(names) if (i % 4 != 0)})


def reconstruct(groups, hosted, result, sizes, sharing):
    left, right = split(groups)
    chosen = {k: days(groups[k]) for k in left}
    available = {k: days([x for x in groups[k] if x.number in hosted]) for k in right}
    entered = {k: series for k, series in available.items() if len(series) >= 8}
    chosen.update(entered)
    sets = {}
    for frame, name, roles in ((left, "text", ["fit_text", "text"]),
                                     (entered, "supplements", ROLES[:6])):
        places = sorted(frame, key=lambda k: _digest("role-"+name, k))
        n = len(places)
        edges = [0, n//3, n] if name == "text" else [0, n//5, n*3//10, n*2//5, n//2, n*3//5, n]
        for k, a, b in zip(roles, edges[:-1], edges[1:], strict=True):
            sets[k] = places[a:b]
    expected = {k: len(v) for k, v in sets.items()}
    assigned = sum(expected.values())
    missing = [k for k in ROLES if expected[k] < MINIMUM[k]]
    need(sizes == dict(eligible_articles=sum(map(len, groups.values())), eligible_journals=len(groups),
                       short=len(groups)-len(left|right), reserved=len(left), candidate_journals=len(right),
                       candidate_articles=sum(len(groups[k]) for k in right), hosted_articles=len(hosted),
                       short_after_condition=len(right)-len(entered), sizes=expected,
                       journals=assigned, articles=8*assigned, minimum=MINIMUM,
                       missing=missing, sufficient=not missing))
    panels = {}
    for k, alternatives in chosen.items():
        panels[k] = [r for i, r in enumerate(alternatives)
                     if any(i*16 <= j*len(alternatives) < (i+1)*16 for j in range(1, 16, 2))]
        need(len(panels[k]) == 8)
    teaching = {person for k, journals in sets.items() if k not in ("text", "supplements")
                for v in journals for row in panels[v] for person in row.people}
    need(set(result) == set(sharing) == set(ROLES))
    for k, journals in sets.items():
        check = []
        for v in journals:
            articles = panels[v]
            prev = k in ("text", "supplements") and any(teaching.intersection(r.people) for r in articles)
            own = any(x.people & y.people for x in articles[:4] for y in articles[4:])
            check.append(dict(group=_digest("journal", v), works=[_digest("entry", x.number) for x in articles],
                              own=own, previous=prev))
        need(result[k] == check)
        need(sharing[k] == dict(linked_to_development=sum(int(r["previous"]) for r in check),
                                linked_to_own_support=sum(int(r["own"]) for r in check),
                                no_match=sum(int(not r["own"] and not r["previous"]) for r in check)))
