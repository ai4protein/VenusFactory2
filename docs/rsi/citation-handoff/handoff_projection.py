"""Project article identities in both historical namespaces and mask the task."""
import json
import re
import secrets
import threading

from handoff_population import PRIVATE
from identity import key, normal
from markup import document, doi, text
from projection import numeric
from transport import digest, need, pack, write

DESIGN = PRIVATE / "designs"
SEALS = PRIVATE / "positions"
MINIMUM = 8


def paths(i):
    need(type(i) is int and i >= 0)
    result = []
    for folder in (DESIGN, SEALS):
        need(not folder.is_symlink() and folder.resolve().parent == PRIVATE.resolve())
        path = folder / f"p{i:06d}.json"
        need(not path.is_symlink())
        result.append(path)
    return result


def title_ascii(value):
    return " ".join(re.findall("[a-z0-9]+", value.lower()))


def source_tags(row):
    """Tags comparable with the old unprefixed metadata and MED citation keys."""
    tags = {"r" + key("med/" + row["i"])}
    for field, prefix in (("t", "t"), ("ascii", "a"), ("d", "d")):
        if row[field]:
            tags.add(prefix + row[field])
    return tags


def tagset(title, dois, numbers):
    tags = set()
    if clean := normal(title):
        tags.update(("t" + key(clean), "r" + key("title/" + clean)))
    if ascii_title := title_ascii(title):
        tags.add("a" + key(ascii_title))
    for value in dois:
        if clean := doi(value):
            tags.update(("d" + key(clean), "r" + key("doi/" + clean)))
    for number in numbers:
        if number.isdigit():
            tags.add("r" + key("med/" + number))
            if number.isascii() and number.strip("0"):
                tags.add("r" + key("med/" + number.lstrip("0")))
    return tags


def links(raw, row, refs):
    """Only called after the original document, identity and licence checks."""
    root = document(raw)
    front = root.find("front/article-meta")
    title = text(front.find("title-group/article-title"))
    titles = tagset(title, [text(e) for e in front.findall("article-id")
                           if e.get("pub-id-type") == "doi"], [row["i"]])
    cited = {}
    for element in root.findall("back/ref-list//ref"):
        rid = element.get("id")
        if rid not in refs:
            continue
        need(rid not in cited)
        title = text(element.find(".//article-title"))
        tags = tagset(title, [text(x) for x in element.iter("pub-id") if x.get("pub-id-type") == "doi"],
                      [text(x) for x in element.iter("pub-id") if x.get("pub-id-type") == "pmid"])
        need(tags.issuperset("r" + alias for alias in refs[rid].aliases))
        cited[rid] = sorted(tags)
    need(set(cited) == set(refs))
    return sorted(source_tags(row) | titles), cited


def store(i, row, meta, citing, refs, anchors, raw):
    design, secret = paths(i)
    need(not design.exists() and not secret.exists())
    source, cited = links(raw, row, refs)
    counts = {k: meta[k] for k in ("contexts", "candidates")}
    need(counts == dict(contexts=len(anchors), candidates=len(refs)))
    summary = dict(counts, type="review" if meta["review"] else "research")
    identities = dict(source_tags=source, reference_tags=[cited[k] for k in sorted(cited)],
                      target_tags=[cited[a.rid] for a in anchors])
    if len(anchors) < MINIMUM:
        block = dict(meta, **identities)
        summary.update(reason="identities")
    else:
        block, targets = numeric(row, meta, citing, refs, anchors)
        block.update(identities)
        hidden = dict(nonce=secrets.token_hex(32), positions=targets)
        write(secret, hidden)
        summary.update(reason="saved", seal=digest(pack(hidden)))
    write(design, block)
    return dict(summary, projection=digest(pack(block)))


class Source:
    """Make the same in-memory bytes available for signature extraction."""
    def __init__(self, reader):
        self.reader = reader
        self.pending = threading.local()

    def fetch(self, article):
        self.pending.data = None
        raw = self.reader(article)
        self.pending.data = (article, raw)
        return raw

    def project(self, i, row, meta, citing, refs, anchors):
        article, raw = self.pending.data
        self.pending.data = None
        need(article == row["c"])
        return store(i, row, meta, citing, refs, anchors, raw)


def identity_block(i, receipt, full=False):
    """Return only author, journal and work signatures unless matrices are requested."""
    p, q = paths(i)
    need(receipt["slot"] == i)
    if receipt.get("reason") not in ("identities", "saved"):
        need(not p.exists() and not q.exists())
        return None
    need(p.is_file() and q.is_file() == (receipt["reason"] == "saved"))
    raw = p.read_bytes()
    need(digest(raw) == receipt["projection"])
    data = json.loads(raw)
    n = data["contexts"]
    need(n == receipt["contexts"] == len(data["target_tags"]))
    need(len(data["reference_tags"]) == data["candidates"] == receipt["candidates"])
    need(bool(n >= MINIMUM) == (receipt["reason"] == "saved"))
    need(data["authors"] and data["issn"])
    names = [data["source_tags"], *data["reference_tags"]]
    need(all(v and sorted(set(v)) == v and all(re.fullmatch("[atdr][0-9a-f]{64}", s) for s in v)
             for v in names))
    need(all(v in data["reference_tags"] for v in data["target_tags"]))
    if n >= MINIMUM:
        need(len(data["markers"]) == len(data["matrix"]) == n)
        need(all(set(tag).issuperset("r" + x for x in ids)
                 for tag, ids in zip(data["target_tags"], data["markers"], strict=True)))
    if not full:
        data.pop("matrix", None)
        data.pop("markers", None)
    return data
