"""Project numeric title features, with separate private outcome files."""
from collections import defaultdict
from hashlib import sha256
from xml.etree import ElementTree as ET
import re

from census import CACHE, YEARS, source, require, start
from scripts.evidence_lab.operator_titles import _normal


def key(text):
    return sha256(text.encode("utf8")).hexdigest() if text else ""


def measure(title, label):
    words = set(title.split())
    terms = set(label.split())
    def stems(items):
        return {s[:5] for s in items if len(s) >= 4}
    def grams(text):
        return {text[i:i+3] for i in range(len(text)-2)}
    overlap = terms & words
    a, b = stems(terms), stems(words)
    g, h = grams(label), grams(title)
    return [len(terms), len(overlap), len(a), len(a & b), len(g), len(g & h),
            int((" "+label+" ") in (" "+title+" ")), int(bool({"protein", "proteins"} & terms))]


def record(entry):
    citation = entry.find("MedlineCitation")
    pid = citation.findtext("PMID")
    node = citation.find("Article/ArticleTitle")
    title = _normal("".join(node.itertext())) if node is not None else ""
    dois = set()
    for tag in (entry.findall("PubmedData/ArticleIdList/ArticleId[@IdType='doi']") +
                citation.findall("Article/ELocationID[@EIdType='doi']")):
        value = re.sub(r"^(https?://(dx\.)?doi\.org/|doi:\s*)", "", (tag.text or "").strip().casefold())
        if value:
            dois.add(key(value))
    features, flags = {}, defaultdict(lambda: [False, False])
    complete = True
    for heading in citation.findall("MeshHeadingList/MeshHeading"):
        desc = heading.find("DescriptorName")
        require(desc is not None and desc.get("UI"), "missing descriptor")
        if desc.get("Type") == "Geographic" or desc.get("AutoHM") == "Y":
            continue
        label = _normal(desc.text or "")
        require(label, "empty descriptor")
        d = key(desc.get("UI"))
        feat = measure(title, label)
        require(d not in features or features[d] == feat, "inconsistent descriptor")
        features[d] = feat
        vals = [x.get("MajorTopicYN") for x in (desc, *heading.findall("QualifierName"))]
        if set(vals) - {"N", "Y"}:
            complete = False
        flags[d][0] |= "Y" in vals
        flags[d][1] |= vals[0] == "Y"
    ordered = sorted(features)
    row = dict(id=pid, journal=key(citation.findtext("MedlineJournalInfo/NlmUniqueID", "").strip()),
               manual=citation.get("IndexingMethod") == "Manual",
               complete=complete, year=int(citation.findtext("DateCompleted/Year", "0")),
               title=key(title), doi=sorted(dois), words=len(set(title.split())),
               protein=bool({"protein", "proteins"} & set(title.split())),
               topics=[[d, *features[d]] for d in ordered])
    # Never infer a negative if an attribute is missing.
    return row, ([flags[d] for d in ordered] if complete else None)


def project(raw, group):
    table = {}
    for entry in ET.fromstring(raw).findall("PubmedArticle"):
        row, flags = record(entry)
        require(row["id"] not in table, "repeated PMID")
        table[row["id"]] = (row, flags)
    require(set(table) == set(group) and len(group) == len(table), "incomplete response")
    return [[table[i][col] for i in group] for col in (0, 1)]


def digest(blob):
    return sha256(blob).hexdigest()


def check_ids(year):
    annual = source.read(CACHE/f"{year}-00.json")["total"]
    items = source.read(CACHE/f"{year}-ids.json")
    allids = set().union(*(source.read(CACHE/f"{year}-{m:02d}.json")["ids"] for m in range(1, 13)))
    require(len(items) == annual and sorted(allids, key=int) == items, "annual IDs")
    return items


SIZE = 180


def acquire():
    start()
    for folder in ("inputs", "sealed", "receipts"):
        (CACHE/folder).mkdir(exist_ok=True)
    for year in YEARS:
        ids = check_ids(year)
        parts = {}
        for n in range(0, len(ids), SIZE):
            batch = ids[n:n+SIZE]
            name = f"{year}-{n//SIZE:04d}.json"
            x, y, receipt = (CACHE/p/name for p in ("inputs", "sealed", "receipts"))
            if not receipt.exists():
                pair = source.fetch(CACHE, "efetch", dict(id=",".join(batch), retmode="xml"),
                                    lambda raw: project(raw, batch))
                first, second = map(source.encoded, pair)
                source.save(x, first)
                source.save(y, second)
                source.save(receipt, source.encoded(dict(inputs=digest(first), sealed=digest(second),
                                                       projected=digest(source.encoded(pair)))))
            info = source.read(receipt)
            require(digest(x.read_bytes()) == info["inputs"] and digest(y.read_bytes()) == info["sealed"],
                    "changed fields")
            parts[name] = digest(receipt.read_bytes())
            if len(parts) % 10 == 1:
                print(year, len(parts), "pages", flush=True)
        source.save(CACHE/f"{year}-pages.json", source.encoded(parts))
        print(year, len(parts), "complete", flush=True)


if __name__ == "__main__":
    acquire()
