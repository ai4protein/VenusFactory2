"""A fixed, label-free sample of indexed bibliographic information."""
from collections import Counter
from datetime import datetime, timezone
import gzip
from hashlib import sha256
from http.client import IncompleteRead
import io
import json
import re
import time
from urllib.parse import urlencode
from urllib.request import urlopen
from xml.etree import ElementTree as xml

import index_frame as frame
from index_frame import encoded, require
from scripts.evidence_lab.operator_titles import _normal


ROOT = frame.PRIVATE/"scope"
MESH = "https://nlmpubs.nlm.nih.gov/projects/mesh/2026/xmlmesh/desc2026.gz"
HOST = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?"
LOG = ROOT/"attempts.jsonl"
SIZE = 180
N = 36000


def key(raw):
    if isinstance(raw, str):
        raw = raw.encode("utf-8")
    return sha256(raw).hexdigest() if raw else ""


def save(path, data):
    blob = encoded(data)
    if path.exists():
        require(not path.is_symlink() and path.read_bytes() == blob, "Replaced projection")
    else:
        with path.open("xb") as stream:
            stream.write(blob)


def hierarchy(raw):
    descriptor_ids = set()
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as handle:
        for _, node in xml.iterparse(handle, events=("end",)):
            if node.tag == "DescriptorRecord":
                paths = node.findall("TreeNumberList/TreeNumber")
                if any(t.text and (t.text == "D12.776" or t.text.startswith("D12.776.")) for t in paths):
                    ui = node.findtext("DescriptorUI")
                    require(ui and ui not in descriptor_ids, "Ambiguous hierarchy")
                    descriptor_ids.add(ui)
                node.clear()
    require("D011506" in descriptor_ids and len(descriptor_ids) > 1, "Hierarchy unavailable")
    return sorted(descriptor_ids)


def roster():
    data = json.loads((frame.HERE/"index_capacity.json").read_bytes())
    source = (frame.PRIVATE/"publications.json").read_bytes()
    require(key(source) == data["log"][-1]["projected"], "Bibliography differs")
    history, info = frame.load_history()
    require(info == data["history"], "History differs")
    distinct = set(json.loads(source))-history[0]
    require(len(distinct) == data["upper_bound"] == 760570, "Unexpected frame")
    return sorted(distinct, key=lambda n:(key("index-scope-v1/"+n),int(n)))[:N], history


def article(node, topics):
    citation = node.find("MedlineCitation")
    pid = citation.findtext("PMID")
    name = citation.find("Article/ArticleTitle")
    title = _normal("".join(name.itertext())) if name is not None else ""
    dois = set()
    for tag in (node.findall("PubmedData/ArticleIdList/ArticleId[@IdType='doi']") +
                citation.findall("Article/ELocationID[@EIdType='doi']")):
        value = re.sub(r"^(https?://(dx\.)?doi\.org/|doi:\s*)", "", (tag.text or "").strip().casefold())
        if value:
            dois.add(key(value))
    headings = citation.findall("MeshHeadingList/MeshHeading/DescriptorName")
    languages = citation.findall("Article/Language")
    year = citation.findtext("Article/Journal/JournalIssue/PubDate/Year", "")
    return dict(number=pid, title=key(title), doi=sorted(dois),
                venue=key(citation.findtext("MedlineJournalInfo/NlmUniqueID","").strip()),
                indexed=citation.get("Status") == "MEDLINE",
                protein=any(h.get("UI") in topics for h in headings),
                literal=bool({"protein", "proteins"} & set(title.split())),
                manual=citation.get("IndexingMethod") == "Manual",
                english=any(lang.text == "eng" for lang in languages),
                year=int(year) if re.fullmatch("[0-9]{4}",year) else None)


def project(raw, group, topics):
    root = xml.fromstring(raw)
    require(root.tag == "PubmedArticleSet" and root.find(".//ERROR") is None, "Invalid lookup")
    items = {}
    for node in root:
        require(node.tag in ("PubmedArticle", "PubmedBookArticle"), "Unexpected record")
        if node.tag == "PubmedArticle":
            record = article(node, topics)
        else:
            record = {"number":node.findtext("BookDocument/PMID"), "book":True}
        n = record["number"]
        require(n in group and n not in items, "Unexpected or repeated record")
        items[n] = record
    return [items.get(n, dict(number=n, missing=True)) for n in group]


def url(group):
    return HOST + urlencode(dict(db="pubmed", tool="VenusFactory2Bibliometrics",
                                 retmode="xml", id=",".join(group)))


def log(event, stage, **kwargs):
    with LOG.open("ab") as stream:
        stream.write(encoded(dict(event, **kwargs, stage=stage, time=datetime.now(timezone.utc).isoformat())))


def receive(name, address, projector, runs, live):
    path = ROOT/(name+".json")
    prior = runs.get(name, [])
    require(all(r["request"] == key(address) for r in prior), "Changed request")
    if path.exists():
        raw = path.read_bytes()
        require(not path.is_symlink() and prior and prior[-1]["stage"] == "success" and
                key(raw) == prior[-1]["projection"], "Incomplete receipt or changed projection")
        return json.loads(raw)
    require(live and all(r["stage"] != "success" for r in prior), "Missing result")
    first = 1+sum(r["stage"] == "started" for r in prior)
    if prior and prior[-1]["stage"] == "started":
        log({k:prior[-1][k] for k in ("page","attempt","request")}, "interrupted")
    require(first <= 4 and (not prior or prior[-1].get("status") not in (401,403,404)), "Retry limit")
    for attempt in range(first, 5):
        event = dict(page=name, request=key(address), attempt=attempt)
        time.sleep(.75 if attempt == 1 else 4*2**(attempt-1))
        log(event, "started")
        try:
            with urlopen(address, timeout=90) as handle:
                require(handle.status == 200, "Unexpected status")
                raw = handle.read()
            event["response"] = key(raw)
            data = projector(raw)
        except (OSError, IncompleteRead, xml.ParseError, ValueError, EOFError) as exc:
            status = getattr(exc, "code", None)
            log(event, "failed", error=type(exc).__name__, status=status)
            if status in (401,403,404) or attempt == 4 or type(exc) is ValueError:
                raise
        else:
            save(path, data)
            log(event, "success", projection=key(encoded(data)))
            return data


def events():
    out = {}
    if LOG.exists():
        for line in LOG.read_bytes().splitlines():
            row = json.loads(line)
            out.setdefault(row["page"], []).append(row)
    return out


def read_sample(numbers, live):
    if live:
        ROOT.mkdir(exist_ok=True)
    require(ROOT.is_dir() and not ROOT.is_symlink(), "Private output")
    runs = events()
    requested = set()

    def get(name, address, decode):
        require(name not in requested, "Repeated lookup")
        requested.add(name)
        return receive(name, address, decode, runs, live)

    branch = set(get("hierarchy", MESH, hierarchy))
    records = []
    for i in range(0, len(numbers), SIZE):
        group = numbers[i:i+SIZE]
        name = f"batch-{i//SIZE:04d}"
        rows = get(name, url(group), lambda x:project(x, group, branch))
        missing = [r["number"] for r in rows if r.get("missing")]
        if missing:
            retry = get(name+"-missing", url(missing), lambda x:project(x, missing, branch))
            extras = {r["number"]:r for r in retry}
            rows = [extras.get(r["number"],r) for r in rows]
        require([r["number"] for r in rows] == group, "Projection order")
        records.extend(rows)
        if live and i//SIZE % 25 == 0:
            print("Projected", len(records), "of", len(numbers), flush=True)
    book = events()
    require(set(book) == requested and {p.stem for p in ROOT.glob("*.json")} == requested,
            "Unmatched requests or records")
    for receipts in book.values():
        require(len(receipts) in (2,4,6,8), "Unmatched attempt")
        for j in range(0, len(receipts), 2):
            a, b = receipts[j:j+2]
            require(a["stage"] == "started" and a["attempt"] == b["attempt"] == j//2+1 and
                    a["request"] == b["request"] and
                    (b["stage"] == "success" if j+2 == len(receipts)
                     else b["stage"] in ("failed","interrupted")), "Invalid recovery")
    return records
