"""Match two representations of article identities. No annotation labels are requested."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile
import json
import os
import re
import xml.etree.ElementTree as xml

HERE = Path(__file__).resolve().parent
PARTS = ("Train", "Dev", "Test", "Craft")
SIZES = (400, 100, 100, 97)
BIO = "c3032230bd89d22a0923d0df6ae943bc8ea37fba7e42dafa7a8dec21bac02d47"
TREE = "aa33f367b13eae8d50d2c312d6204e9b90ee43bf"
MANIFEST = "92f3e6a8ae47e48c4f3f5ac0cf54767ac7e903ecd382f92f4b83baf4ae2269cb"
PROTOCOL = "e06124ef62237ef06aec2cc919c94c04b9413629e58d80461af8e1001e72f65f"
PR = "concept-annotation/PR/PR/Annotations/"
CONVERSION = "b9297283a63208c30086cba490b3ab4c8f66f9e43f9a1cd6007e388f08ff7069"
MAPPING = "f64dec23f29b8d381b6a9f9ef8ea21bdb08c871ab5872cac193c54a819eb4943"
NUMBERS = "50990015f0fdfc9f77c6cd489a852e6ed7bb1ca904c94308cadbc7726ab029d2"


def need(condition, name="identity mismatch"):
    if not condition:
        raise ValueError(name)


def home():
    parent = Path(os.environ["VF2_AUDIT_AUX"])
    root = parent / "index25"
    need(parent.is_absolute() and root.resolve() == root and root.is_dir(), "supply the private input root")
    return root


def sha(value):
    return sha256(value).hexdigest()


def pack(value):
    return (json.dumps(value, ensure_ascii=True, allow_nan=False, sort_keys=True, separators=(",", ":")) + "\n").encode()


def read(path, key=None):
    need(path.resolve() == path and path.is_file(), path.name)
    data = path.read_bytes()
    if key is not None:
        need(sha(data) == key, path.name)
    return data


def store(path, raw, create):
    need(path.resolve() == path, "refuse alias")
    if create:
        with path.open("xb") as sink:
            need(sink.write(raw) == len(raw))
    need(read(path) == raw, path.name)


def accession(value):
    need(type(value) is str and re.fullmatch(r"[1-9][0-9]{0,11}", value), "invalid MED identifier")
    return value


def titles(raw):
    found = {}
    for line in raw.decode("utf-8").splitlines():
        if "|t|" in line:
            key, title = line.split("|t|", 1)
            need(title.strip() and accession(key) not in found, "ambiguous PubTator title")
            found[key] = title
    return found


def paired(docs, names, expected):
    need(len(docs) == len(names) == expected, "split size")
    seen = set()
    for doc in docs:
        number = accession(doc["id"])
        passages = doc["passages"]
        need(number not in seen and len(passages) == 2, "duplicate identifier or layout")
        seen.add(number)
        first, second = passages
        title = first["text"]
        need(first["offset"] == 0 and second["offset"] == len(title) + 1, "passage start")
        need(names.get(number) == title, "independent title check")
        yield number, title, (), ()


def bio(root):
    source = root / "bio.zip"
    read(source, BIO)
    with ZipFile(source) as arc:
        need(len(arc.namelist()) == len(set(arc.namelist())), "ambiguous archive entry")
        for tag, size in zip(PARTS[:3], SIZES[:3], strict=True):
            key = "BioRED/" + tag
            records = json.loads(arc.read(key + ".BioC.JSON"))["documents"]
            other = titles(arc.read(key + ".PubTator"))
            for item in paired(records, other, size):
                yield (tag, *item)


def meta(raw, linked=None):
    need(b"<!ENTITY" not in raw.upper() and 80 < len(raw) < 10000000, "unexpected article markup")
    root = xml.fromstring(raw)
    article, = root.findall("front/article-meta")
    ids = {}
    for node in article.findall("article-id"):
        key = node.get("pub-id-type")
        if key in {"pmid", "doi", "pmc", "pmcid"}:
            value = (node.text or "").strip()
            need(value and ids.get(key, value) == value, "identifier conflict")
            ids[key] = value
    node, = article.findall("title-group/article-title")
    title = "".join(node.itertext()).strip()
    need(bool(title), "empty title")
    pmids = tuple(ids[k] for k in ("pmc", "pmcid") if k in ids)
    if linked is None:
        need("pmid" in ids, "no PMID")
        number = accession(ids["pmid"])
    else:
        number, code = linked
        need(ids.get("pmid", number) == number, "XML and official article list differ")
        need(all(v.upper().removeprefix("PMC") == code[3:] for v in pmids), "PMC mismatch")
        pmids = (code,)
    return number, title, (ids["doi"],) if "doi" in ids else (), pmids


def inventory(root):
    data = json.loads(read(root / "craft-inputs.json", MANIFEST))
    need(len(data) == 294, "distribution")
    for k, (n, digest) in data.items():
        need(0 < n < 10000000 and re.fullmatch(r"[0-9a-f]{64}", digest), "CRAFT member")
        p = root / "craft-snapshot" / k
        need(p.resolve() == p and p.is_relative_to(root / "craft-snapshot"), "CRAFT path")
    return data


def mapping(table, numbers):
    expected = [accession(n) for n in numbers.decode().splitlines()]
    raw = table.decode().splitlines()
    need(raw and raw[0].startswith("#Format") and len(set(expected)) == len(expected), "identifier header")
    matched = {}
    for row in raw[1:]:
        name, pmc, med = row.split("\t")
        need(name not in matched and name.endswith(".nxml") and "/" not in name, "ambiguous file")
        need(re.fullmatch(r"PMC[1-9][0-9]*", pmc), "PMCID")
        matched[name] = (accession(med), pmc)
    need(sorted(v[0] for v in matched.values()) == sorted(expected), "official PMID list")
    need(len(set(x[1] for x in matched.values())) == len(matched), "ambiguous PMCID")
    return matched


def converted(raw):
    response = json.loads(raw)
    records = response["records"]
    ids = {accession(str(x["pmid"])): (x["pmcid"], x["doi"].lower()) for x in records}
    need(len(ids) == len(records) == len({x[0] for x in ids.values()}), "overlapping identifiers")
    need(all(re.fullmatch(r"PMC[1-9][0-9]*", p) and d.startswith("10.") for p, d in ids.values()))
    return ids


def craft(root):
    data = inventory(root)
    public = converted(read(root / "pmc-ids.json", CONVERSION))
    names = root / "craft-snapshot" / "articles" / "ids"
    index = mapping(read(names / "craft-idmappings.txt", MAPPING), read(names / "craft-pmids.txt", NUMBERS))
    numbers = set()
    files = sorted(k for k in data if k.startswith("articles/nxml/") and k.endswith(".nxml"))
    need(len(files) == SIZES[3] and {"articles/nxml/" + k for k in index} == set(files), "article count")
    for name in files:
        n, key = data[name]
        raw = read(root / "craft-snapshot" / name, key)
        need(n == len(raw))
        num, title, dois, pmcs = meta(raw, index[Path(name).name])
        need(num not in numbers, "duplicate MED in CRAFT")
        numbers.add(num)
        need("articles/txt/" + num + ".txt" in data and PR + num + ".xml" in data, "unaligned article")
        official, full_doi = public[num]
        need(pmcs == (official,) and (not dois or dois[0].lower() == full_doi), "independent link")
        yield "Craft", num, title, (full_doi,), pmcs
    need(numbers == set(public), "whole conversion")


def index(tags):
    read(HERE / "COVERAGE.md", PROTOCOL)
    src = home()
    rows = []
    for source in (bio, craft):
        for group, number, name, dois, pmcs in source(src):
            keys = sorted(set(tags(name, dois, [number], pmcs)))
            need(all(re.fullmatch(r"[tradp][0-9a-f]{64}", k) for k in keys), "identity tags")
            need(any(k[0] == "t" for k in keys) and any(k[0] == "r" for k in keys), "title and identifier")
            rows.append(dict(group=group, number=number, keys=keys))
    need(Counter(z["group"] for z in rows) == dict(zip(PARTS, SIZES, strict=True)), "partitions")
    return rows
