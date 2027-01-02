"""Private corpus adapters. Identity projection and mention reading are separate."""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
import gzip
import html
import io
import re
import unicodedata
from xml.etree import ElementTree as ET

from acquire import LIMITS, content, digest, identifiers, need

NLM = "nlm"
MM = "med"
PARTITIONS = ((NLM, "train"), (NLM, "test"), (MM, "trng"), (MM, "dev"), (MM, "test"))
EXAMPLES = ("25763772", "33839304", "35849818", "39126204", "22151929", "26380306")
METHODS = (
    "MedMentions: A Large Biomedical Corpus Annotated with UMLS Concepts",
    "NLM-Gene, a richly annotated gold standard dataset for gene entities that addresses ambiguity "
    "and multi-species gene recognition",
    "BioRED: a rich biomedical relation extraction dataset",
    "The biomedical relationship corpus of the BioRED track at the BioCreative VIII challenge "
    "and workshop",
    "The Protein-Protein Interaction tasks of BioCreative III: classification/ranking of articles "
    "and linking bio-ontology concepts to full text",
    "GNormPlus: An Integrative Approach for Tagging Genes, Gene Families, and Protein Domains",
)


def hashed(value):
    return digest(value.encode("utf8"))


def title_keys(title):
    result = set()
    plain = re.sub(r"</?[A-Za-z][^<>]{0,256}>", " ", html.unescape(title))
    for text in (title, plain):
        folded = unicodedata.normalize("NFKC", text).casefold()
        normalized = " ".join(re.findall(r"[^\W_]+", folded))
        if normalized:
            result.add("t"+hashed(normalized))
            result.add("r"+hashed("title/"+normalized))
        simple = " ".join(re.findall("[a-z0-9]+", text.lower()))
        if simple:
            result.add("a"+hashed(simple))
    need(result, "Title without an identity key")
    return result


def med_key(number):
    need(re.fullmatch(r"[1-9][0-9]{0,8}", number))
    return "r"+hashed("med/"+number)


def examples():
    return {med_key(x) for x in EXAMPLES} | set.union(*(title_keys(x) for x in METHODS))


def normalize(name):
    return "".join(c for c in unicodedata.normalize("NFKC", name).casefold() if c.isalnum())


@dataclass(frozen=True, repr=False)
class Record:
    corpus: str
    period: str
    number: str
    title: str
    payload: object

    @property
    def aliases(self):
        return title_keys(self.title) | {med_key(self.number)}

    @property
    def ticket(self):
        return hashed(self.corpus+"/"+self.number)

    @property
    def order(self):
        return hashed("mention39/"+self.number)


def integer(text):
    need(type(text) is str and re.fullmatch("[0-9]{1,9}", text), "Invalid offset")
    return int(text)


def xml_record(raw, number, period):
    need(len(raw) <= LIMITS["xml"] and b"<!ENTITY" not in raw.upper() and b"\x00" not in raw,
         "Unsafe or unsupported XML")
    root = ET.fromstring(raw)
    docs = [root] if root.tag == "document" else root.findall("document")
    need(len(docs) == 1 and root.tag in ("collection", "document"), "Expected one BioC document")
    doc = docs[0]
    need(doc.findtext("id", "").strip() == number, "Document identity")
    passages = doc.findall("passage")
    need(passages and passages[0].findtext("text", "").strip(), "Title missing")
    return Record(NLM, period, number, passages[0].findtext("text"), passages)


def listing(raw, parts):
    need(len(raw) <= LIMITS["gz"])
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as handle:
        limit = 90*2**20
        payload = handle.read(limit+1)
    need(len(payload) <= limit)
    lines = payload.decode("utf-8-sig").replace("\r\n", "\n").strip("\n")
    seen = set()
    for part in re.split("\n\n+", lines):
        title, abstract, *rows = part.split("\n")
        number, code, text = title.split("|", 2)
        need(code == "t" and text.strip() and abstract.startswith(number+"|a|"), "PubTator header")
        need(number in parts and number not in seen, "Unexpected article number")
        seen.add(number)
        yield Record(MM, parts[number], number, text, (abstract.split("|", 2)[2], rows))
    need(seen == set(parts), "Missing article")


def records(base):
    roles = {}
    for corpus, part in PARTITIONS:
        name = (part if corpus == NLM else "mm_"+part)+".lst"
        for number in identifiers(content(base, name, LIMITS["list"])):
            need((corpus, number) not in roles)
            roles[corpus, number] = part
    nlm = sorted((k for c, k in roles if c == NLM), key=int)
    med = {k: p for (c, k), p in roles.items() if c == MM}
    need(len(nlm) == 550 and len(med) == 4392)
    for i, number in enumerate(nlm):
        raw = content(base, f"a{i:03}.xml", LIMITS["xml"])
        yield xml_record(raw, number, roles[NLM, number])
    yield from listing(content(base, "mm.gz", LIMITS["gz"]), med)


def queries(items):
    names, counts = {}, Counter()
    for paper in items:
        need(paper.ticket not in names and (paper.corpus, paper.period) in PARTITIONS)
        names[paper.ticket] = sorted(paper.aliases)
        counts[paper.corpus+"_"+paper.period] += 1
    return names, dict(counts)


@dataclass(frozen=True, repr=False)
class Span:
    start: int
    end: int
    name: str
    identity: str
    protein_type: bool


def make_span(article, offset, left, right, text, key, flag, counts):
    i, j = left-offset, right-offset
    need(0 <= i < j <= len(article) and article[i:j] == text, "Unexpected annotation offsets")
    word = normalize(text)
    if word:
        return Span(left, right, word, key, flag)
    counts["empty"] += 1
    return None


def full_mentions(record, counts):
    abstract, rows = record.payload
    text = record.title+" "+abstract
    for line in rows:
        parts = line.split("\t")
        need(len(parts) == 6 and parts[0] == record.number, "Unexpected PubTator row")
        _, i, j, surface, category, key = parts
        types = {s.strip() for s in category.split(",")}
        counts["annotations"] += 1
        if not types.intersection(("T028", "T116")):
            counts["scope"] += 1
            continue
        if not re.fullmatch(r"C[0-9]+", key) or not int(key[1:]):
            counts["unlinked"] += 1
            continue
        yield make_span(text, 0, integer(i), integer(j), surface, key, "T116" in types, counts)


def info(element):
    details = defaultdict(set)
    for item in element.findall("infon"):
        details[normalize(item.attrib.get("key", ""))].add((item.text or "").strip())
    return details


def gene_mentions(record, counts):
    end_of_passage = 0
    for idx, passage in enumerate(record.payload):
        text = passage.findtext("text", "")
        offset = integer(passage.findtext("offset"))
        role = {normalize(s) for s in info(passage).get("type", ())}
        if role:
            need(role <= ({"title", "front"} if idx == 0 else {"abstract", "abstracttext"}),
                 "Unexpected passage role")
        need(offset >= end_of_passage and not passage.findall("sentence/annotation"), "Paragraph order")
        end_of_passage = offset+len(text)
        for item in passage.findall("annotation"):
            counts["annotations"] += 1
            fields = info(item)
            types = {normalize(s) for s in fields["type"]}
            if not types.intersection({"gene", "protein", "geneorprotein", "geneprotein", "geneproduct"}):
                counts["scope"] += 1
                continue
            positions = item.findall("location")
            if len(positions) != 1:
                counts["discontinuous"] += 1
                continue
            ids = set().union(*(fields[s] for s in
                                ("geneid", "identifier", "ncbigene", "ncbigeneid", "entrezgeneid")))
            if len(ids) != 1:
                counts["unlinked"] += 1
                continue
            match = re.fullmatch(r"(?:(?:GeneID|NCBIGene|Gene):)?([1-9][0-9]*)", next(iter(ids)), re.I)
            if not match:
                counts["unlinked"] += 1
                continue
            location = positions[0]
            left = integer(location.get("offset"))
            right = left+integer(location.get("length"))
            yield make_span(text, offset, left, right, item.findtext("text"),
                            match.group(1), False, counts)


def retained(record):
    need(record.corpus in (NLM, MM))
    counts, by_interval = Counter(), defaultdict(list)
    for mention in (gene_mentions if record.corpus == NLM else full_mentions)(record, counts):
        if mention:
            by_interval[mention.start, mention.end].append(mention)
    keep = []
    for loc in sorted(by_interval, key=lambda k: (k[0], -k[1])):
        spans = by_interval[loc]
        first = spans[0]
        need(all(v.name == first.name for v in spans))
        if len({v.identity for v in spans}) != 1:
            counts["ambiguous"] += len(spans)
            continue
        counts["collapsed"] += len(spans)-1
        if keep and first.start < keep[-1].end:
            counts["overlap"] += 1
            continue
        keep.append(Span(*loc, first.name, first.identity, any(v.protein_type for v in spans)))
    counts["retained"] += len(keep)
    need(sum(counts.values()) == 2*counts["annotations"], "Span accounting")
    return tuple(keep), counts
