"""Project only bibliographic signatures and the words required for record linkage."""

from collections import Counter
import json
import re

import baseline_parts as source
from identity import key, normal, serials
from markup import terms
from transport import digest, need, pack

PUB = source.ROOT.parent / "action-credit"
SCOPE = source.PRIVATE.parent / "index-frame-validation" / "scope"
TOPICS = SCOPE / "hierarchy.json"
TREE = "ba4be5598301207f71271c05d09a60d096653a9d93640125828dcb0a5ce04138"
BOOK = "ac5542d48ca18bad6fe1882bb5744462eaf1726968fdfdea10d10408d0a8734c"
KEYWORDS = frozenset(("protein", "proteins"))
FIRST = 1980
LAST = 2006
BREAK = 2000


def scope():
    book = PUB / "scope_log.json"
    need(digest(book.read_bytes()) == BOOK and not book.is_symlink())
    entry = json.loads(book.read_bytes())[1]
    need(entry["page"] == "hierarchy" and entry["projection"] == TREE)
    need(not TOPICS.is_symlink() and not SCOPE.is_symlink())
    raw = TOPICS.read_bytes()
    need(digest(raw) == TREE)
    ids = json.loads(raw)
    need(len(ids) == 3851 and ids == sorted(set(ids)))
    need(all(re.fullmatch(r"D[0-9]+", k) for k in ids))
    return frozenset(ids)


def text(node):
    return "".join(node.itertext()).strip() if node is not None else ""


def normalized_doi(value):
    return re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", value.strip().casefold()).strip()


def doi_keys(value):
    clean = normalized_doi(value)
    return [key(clean), key("doi/" + clean)] if clean else None


def identities(node, c, title):
    title_key = normal(title)
    nums = [
        text(item).upper()
        for item in node.findall("PubmedData/ArticleIdList/ArticleId[@IdType='pmc']")
    ]
    canonical = sorted({i for i in nums if re.fullmatch("PMC[1-9][0-9]+", i)})
    candidates = node.findall("PubmedData/ArticleIdList/ArticleId[@IdType='doi']") + c.findall(
        "Article/ELocationID[@EIdType='doi']"
    )
    aliases = sorted({tuple(pair) for x in candidates if (pair := doi_keys(text(x)))})
    return [
        source.med_id(c),
        canonical,
        key(title_key),
        key(" ".join(re.findall("[a-z0-9]+", title.lower()))),
        aliases,
    ]


def author_keys(c):
    signatures = set()
    for author in c.findall("Article/AuthorList/Author"):
        if author.get("ValidYN") == "N":
            continue
        family = normal(author.findtext("LastName", ""))
        given = normal(author.findtext("ForeName", ""))
        initials = normal(author.findtext("Initials", "")).replace(" ", "")
        if family and initials:
            signatures.add(key("initials/" + family + "/" + initials))
        if family and given and len(given.split()[0]) >= 3:
            signatures.add(key("name/" + family + "/" + given))
        for k in author.findall("Identifier"):
            if k.get("Source", "").lower() != "orcid":
                continue
            v = re.sub(r"^https?://orcid\.org/", "", text(k).lower())
            if re.fullmatch(r"\d{4}-\d{4}-\d{4}-\d{3}[0-9x]", v):
                signatures.add(key("orcid/" + v))
    return sorted(signatures)


def title_tags(c):
    name = c.findtext("Article/Journal/Title", "")
    abbrev = c.findtext("Article/Journal/ISOAbbreviation", "")
    return sorted({key(s) for t in (name, abbrev) if (s := normal(t))})


def venue(c):
    ids = sorted(
        {
            s
            for path in ("Article/Journal/ISSN", "MedlineJournalInfo/ISSNLinking")
            for n in c.findall(path)
            for s in serials(text(n))
        }
    )
    unique = key(c.findtext("MedlineJournalInfo/NlmUniqueID", "").strip())
    return [unique, ids, title_tags(c)]


def words(item):
    return [w for w in terms(item) if w not in KEYWORDS]


def contains_literal(c, title):
    if not KEYWORDS.isdisjoint(normal(title).split()):
        return True
    for expr in (
        "Article/Abstract/AbstractText",
        "OtherAbstract/AbstractText",
        "KeywordList/Keyword",
    ):
        if any(not KEYWORDS.isdisjoint(normal(text(t)).split()) for t in c.findall(expr)):
            return True
    return False


def query(headings):
    """Ordering uses descriptor strings only. No title is an argument."""
    labels = {}
    for heading in headings:
        descriptor = heading.find("DescriptorName")
        clean = normal(text(descriptor))
        if not clean:
            return None
        flags = [s.get("MajorTopicYN") for s in heading]
        if not flags or not set(flags) <= {"Y", "N"}:
            return None
        labels[clean] = labels.get(clean, False) or "Y" in flags

    def take(major, limit):
        ranked = sorted(
            [s for s, role in labels.items() if role == major],
            key=lambda s: (key("heading/label/" + s), s),
        )
        return [w for s in ranked for w in words(s)][:limit]

    primary = take(True, 26)
    secondary = take(False, 12)
    if len(primary) + len(secondary) < 6:
        return None
    return [primary, secondary]


def project(node, branch):
    c = node.find("MedlineCitation")
    year = c.findtext("Article/Journal/JournalIssue/PubDate/Year", "").strip()
    title = text(c.find("Article/ArticleTitle"))
    identity = identities(node, c, title)
    journal = venue(c)

    def reject(reason):
        return [*identity, journal, None], reason

    if not re.fullmatch(r"[0-9]{4}", year) or not FIRST <= int(year) <= LAST:
        return reject("period")
    if not any(x.text == "eng" for x in c.findall("Article/Language")):
        return reject("language")
    if c.get("Status") != "MEDLINE" or c.get("IndexingMethod") != "Manual":
        return reject("indexing")
    headings = c.findall("MeshHeadingList/MeshHeading")
    if not any(
        h.get("UI") in branch for h in c.findall("MeshHeadingList/MeshHeading/DescriptorName")
    ):
        return reject("scope")
    if contains_literal(c, title):
        return reject("literal")
    if not all(journal) or not normal(c.findtext("Article/Journal/Title", "")):
        return reject("journal")
    if not (authors := author_keys(c)):
        return reject("authors")
    tokens = words(title)
    if not (identity[2] and identity[3] and 3 <= len(tokens) <= 60):
        return reject("title")
    if (descriptors := query(headings)) is None:
        return reject("descriptors")
    return [
        *identity,
        journal,
        [int(year), authors, tokens, descriptors, key("title/" + normal(title))],
    ], "projected"


def extract(records, branch):
    output, flow, years = [], Counter(), Counter()
    for article in records:
        row, reason = project(article, branch)
        output.append(row)
        flow[reason] += 1
        if reason == "projected":
            years[str(row[-1][0])] += 1
    n = len(output)
    need(n and n == sum(flow.values()) and flow["projected"] == sum(years.values()))
    return dict(records=n, flow=flow, by_year=years), output


def projection_check(rows, summary):
    need(len(rows) == summary["records"] and sum(summary["flow"].values()) == len(rows))
    years = Counter()
    for i, pmcs, title, ascii_name, dois, v, record in rows:
        need(re.fullmatch("[1-9][0-9]{0,8}", i) and pmcs == sorted(set(pmcs)))
        need(all(re.fullmatch("PMC[1-9][0-9]+", c) for c in pmcs))
        need(len(v) == 3 and v[1] == sorted(set(v[1])) and v[2] == sorted(set(v[2])))
        need(all(re.fullmatch(r"[0-9]{7}[0-9X]", s) for s in v[1]))
        need(all(len(pair) == 2 for pair in dois))
        hashes = [title, ascii_name, v[0], *v[2], *(x for pair in dois for x in pair)]
        if record is not None:
            year, authors, words_list, (primary, aux), name = record
            need(type(year) is int and FIRST <= year <= LAST)
            need(authors and authors == sorted(set(authors)) and all(v))
            need(all(h and type(h) is str for h in [title, ascii_name, *authors, name]))
            hashes.extend([*authors, name])
            need(
                3 <= len(words_list) <= 60
                and len(primary) <= 26
                and len(aux) <= 12
                and len(primary) + len(aux) >= 6
            )
            for w in [*words_list, *primary, *aux]:
                need(type(w) is str and 2 <= len(w) <= 36 and w not in KEYWORDS)
            years[str(year)] += 1
        need(all(h is None or re.fullmatch("[0-9a-f]{64}", h) for h in hashes))
    need(
        dict(years) == summary["by_year"]
        and sum(years.values()) == summary["flow"].get("projected", 0)
    )
    return digest(pack(rows))
