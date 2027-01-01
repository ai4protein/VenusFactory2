"""Derive only identities, article flags and the digest of candidate words."""
from datetime import date
import re

from archive_client import need, order, pack, sha
import text_fields as text
from prior_pool import previous
from screen_records import CHECKS

pairing = previous.prior.pairing
normal = previous.m.normal
LINKS = ("retract", "errat", "concern", "correct", "corrigend", "republish")
NOTICES = previous.m.NOTICES | {"erratum", "retraction", "correction", "corrigendum", "corrected article"}


def string(item, k):
    v = item.get(k) or ""
    need(isinstance(v, str))
    return v.strip()


def section(item, group):
    value = item.get(group) or {}
    need(type(value) is dict)
    return value


def elements(item, group, field):
    values = section(item, group).get(field) or []
    need(type(values) is list)
    return values


def words(item, group, field):
    values = elements(item, group, field)
    need(all(isinstance(k, str) for k in values))
    return [k.strip() for k in values if k.strip()]


def keywords(item):
    entries = elements(item, "keywordList", "keyword")
    need(all(k is None or isinstance(k, str) for k in entries))
    names = [k.strip() for k in entries if k is not None and k.strip()]
    return [v for k in names if (v := text.clean(k))]


def linked(item):
    for note in elements(item, "commentCorrectionList", "commentCorrection"):
        kind = "".join(normal(string(note, "type")))
        if not kind or any(part in kind for part in LINKS):
            return True
    return False


def names(item, reader):
    result = set()
    for author in elements(item, "authorList", "author"):
        last = text.clean(string(author, "lastName"))
        initials = text.clean(string(author, "initials"))
        if last and initials:
            parts = normal(last + " " + initials)
            if len(parts) >= 2:
                result.add(reader.key("author/" + " ".join(parts)))
    return sorted(result)


def journal(item, reader):
    value = section(section(item, "journalInfo"), "journal")
    labels = [text.clean(string(value, k)) for k in ("title", "isoabbreviation", "medlineAbbreviation")]
    linked = {"j" + reader.key(" ".join(normal(k))) for k in labels if normal(k)}
    serials = {"s" + reader.key(k) for field in ("issn", "essn") for k in reader.serials(string(value, field))}
    code = string(value, "nlmid")
    numbers = {"m" + reader.key(code)} if code else set()
    return bool(normal(labels[0]) and serials), sorted(linked | serials | numbers)


def aliases(item, number, title, reader):
    need(item["source"] == "MED" and item["id"] == item["pmid"] == number)
    need(re.fullmatch(r"[1-9][0-9]{0,10}", number))
    pmc = string(item, "pmcid").upper()
    related = [k.upper() for k in words(item, "fullTextIdList", "fullTextId")]
    archives = {v for v in related if v.startswith("PMC")}
    conflict = bool(pmc and related and pmc not in related)
    if pmc:
        archives.add(pmc)
    if len(archives) > 1 or any(not re.fullmatch(r"PMC[1-9][0-9]*", v) for v in archives):
        conflict = True
    doi = string(item, "doi")
    keys = reader.tags(title, [doi], [number], archives)
    keys.update(reader.tags(string(item, "title"), [], []))
    need(keys and all(re.fullmatch("[trpda][a-f0-9]{64}", v) for v in keys))
    return conflict, sorted(keys)


def describe(item, number, day, reader):
    year = date.fromisoformat(day).year
    need(2016 <= year <= 2025)
    title = text.clean(string(item, "title"))
    conflict, tags = aliases(item, number, title, reader)
    serial, group = journal(item, reader)
    people = names(item, reader)
    kinds = {" ".join(normal(z)) for z in words(item, "pubTypeList", "pubType")}
    languages = set(normal(string(item, "language")))
    body = text.abstract(item)
    tokens = pairing.occurrences(body)
    size = len(pairing.distinct(tokens))
    domain = any(pairing.spelling(v[3]) in ("protein", "proteins") for v in tokens)
    flags = {"metadata": string(item, "firstPublicationDate") != day or "journal article" not in kinds,
             "identifier_conflict": conflict, "notice": bool(kinds & NOTICES or linked(item)),
             "no_title": len(normal(title)) < 6, "language": languages.isdisjoint(("eng", "english")),
             "no_abstract": not body, "topic": not domain, "keywords": not keywords(item),
             "serial": not serial, "author": not people, "short": size < 80}
    need(tuple(flags) == CHECKS)
    return dict(number=number, year=year, day=day, keys=tags, numbers=[number], venues=group, people=people,
                flags=[k for k in flags if flags[k]], distinct=size, words=sha(pack(tokens)),
                key=order("article", number))
