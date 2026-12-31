"""Separate article identity and word positions from the later binary outcomes."""
from collections import Counter
import re

from literature_http import need, pack, sha
import prior_articles as p

ORDERING = "common-edit-2026-a"
normal = p.article_links.normal
STEPS = ("heading", "identifier_conflict", "notice", "no_title", "language", "no_abstract",
         "keywords", "serial", "author", "short", "duplicate", "identities", "expanded", "additional_intake",
         "web", *p.screen_index.ORDER[1:])
NOTICES = {"retracted publication", "retraction of publication", "published erratum", "expression of concern",
           "comment", "duplicate publication", "editorial", "corrected and republished article"}
EVIDENCE = {"retractionin", "erratumin", "expressionofconcernin", "retractionof", "erratumfor",
            "expressionofconcernfor", "republishedin", "correctedandrepublishedin"}


def order(domain, *extra):
    return sha(pack([ORDERING, domain, *extra]))


def content(element):
    return "" if element is None else "".join(element.itertext()).strip()


def keywords(citation):
    for node in citation.findall("./KeywordList[@Owner='NOTNLM']/Keyword"):
        text = content(node)
        if text:
            yield text


def abstract(article):
    return [content(node) for node in article.findall("Abstract/AbstractText")
            if not re.match(r"key\s*words?\b", node.get("Label", "").strip(), re.I)
            and not re.match(r"key\s*words?\s*:", content(node), re.I) and content(node)]


def pick(number, words):
    eligible = p.pairing.distinct(words)
    return sorted(eligible, key=lambda j: order("positions", number, j))[:80]


def names(citation, reader):
    result = set()
    for entry in citation.findall("Article/AuthorList/Author"):
        family, initials = content(entry.find("LastName")), content(entry.find("Initials"))
        if family and initials and entry.get("ValidYN") != "N":
            parts = normal(family + " " + initials)
            if len(parts) >= 2:
                result.add(reader.key("author/" + " ".join(parts)))
    return sorted(result)


def journal(citation, reader):
    texts = (content(citation.find("Article/Journal/Title")), content(citation.find("Article/Journal/ISOAbbreviation")),
             content(citation.find("MedlineJournalInfo/MedlineTA")))
    labels = {"j" + reader.key(" ".join(normal(value))) for value in texts if normal(value)}
    issns = [content(v) for v in citation.findall("Article/Journal/ISSN")]
    issns.append(content(citation.find("MedlineJournalInfo/ISSNLinking")))
    series = {"s" + reader.key(k) for value in issns for k in reader.serials(value)}
    code = content(citation.find("MedlineJournalInfo/NlmUniqueID"))
    ids = {"m" + reader.key(code)} if code else set()
    return bool(normal(texts[0]) and series), sorted(labels | series | ids)


def identifiers(entry, number, title, reader):
    med, pmc, dois = {number}, set(), set()
    for field in entry.findall("./PubmedData/ArticleIdList/ArticleId"):
        code = field.get("IdType", "").casefold()
        value = content(field)
        if code == "pubmed" and value:
            med.add(value)
        if code == "pmc" and value:
            pmc.add(value.upper())
        if code == "doi" and reader.doi(value):
            dois.add(reader.doi(value))
    for field in entry.findall("./MedlineCitation/Article/ELocationID[@EIdType='doi']"):
        value = reader.doi(content(field))
        if field.get("ValidYN", "Y") == "Y" and value:
            dois.add(value)
    conflict = len(med) != 1 or len(pmc) > 1 or len(dois) > 1
    valid = sorted(z for z in med if re.fullmatch("[1-9][0-9]{0,11}", z))
    need(number in valid)
    return conflict, valid, sorted(reader.tags(title, dois, valid, pmc))


def describe(entry, number, year, reader):
    citation = entry.find("MedlineCitation")
    need(citation is not None and content(citation.find("PMID")) == number)
    articles = citation.findall("Article")
    need(len(articles) == 1)
    article = articles[0]
    title = content(article.find("ArticleTitle"))
    conflict, ids, tags = identifiers(entry, number, title, reader)
    serial, group = journal(citation, reader)
    authors = names(citation, reader)
    types = {content(v).casefold() for v in article.findall("PublicationTypeList/PublicationType")}
    notes = {v.get("RefType", "").lower() for v in citation.findall("CommentsCorrectionsList/CommentsCorrections")}
    headings = {content(x).casefold() for x in citation.findall("MeshHeadingList/MeshHeading/DescriptorName")}
    language = {content(x).lower() for x in article.findall("Language")}
    lines = abstract(article)
    words = p.pairing.occurrences(lines)
    n = len(p.pairing.distinct(words))
    flags = {"heading": not bool(headings & {"protein domains", "proteomics"}) or "journal article" not in types,
             "identifier_conflict": conflict, "notice": bool(types & NOTICES or notes & EVIDENCE),
             "no_title": len(normal(title)) < 6, "language": "eng" not in language,
             "no_abstract": not lines, "keywords": not any(keywords(citation)),
             "serial": not serial, "author": not authors, "short": n < 80}
    need(tuple(flags) == STEPS[:10] and tags)
    need(all(re.fullmatch("[trpda][a-f0-9]{64}", z) for z in tags))
    return dict(number=number, year=year, keys=tags, numbers=ids, venues=group, people=authors,
                flags=[k for k in flags if flags[k]], distinct=n, words=sha(pack(words)),
                key=order("article", number))


def exclude(records, old, history):
    """Ambiguous and previously seen records can exclude a second record even when ineligible."""
    counts = Counter()
    for r in records:
        need(r["keys"] and len(set(r["keys"])) == len(r["keys"]))
        counts.update(r["keys"])
    need(set(history) == set(p.screen_index.ORDER[1:]))
    extra = {k: set(old[k]) for k in ("identities", "expanded", "additional", "web")}
    extra["additional_intake"] = extra.pop("additional")
    need(set(extra).isdisjoint(history) and len(set(STEPS)) == len(STEPS))
    sets = {"duplicate": {key for key, n in counts.items() if n > 1}, **extra, **history}
    checked = []
    for row in records:
        found = set(row["flags"]) | {k for k, tags in sets.items() if not tags.isdisjoint(row["keys"])}
        ordered = [k for k in STEPS if k in found]
        need(set(ordered) == found)
        checked.append(dict(row, reasons=ordered, reason=ordered[0] if ordered else "eligible"))
    need(len(checked) == len({row["number"] for row in checked}))
    return checked


def summary(records):
    primary = Counter(r["reason"] for r in records)
    all_flags = Counter(k for r in records for k in r["reasons"])
    need(sum(primary.values()) == len(records))
    return dict(input=len(records), first={k: primary[k] for k in (*STEPS, "eligible")},
                multiple=sum(len(r["reasons"]) > 1 for r in records),
                any_match={k: all_flags[k] for k in STEPS})
