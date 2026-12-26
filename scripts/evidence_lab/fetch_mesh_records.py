"""Collect PubMed bibliographic fields. Store neither abstracts nor article text."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import time
from urllib.parse import urlencode
from urllib.request import urlopen
from xml.etree import ElementTree as xml

from scripts.evidence_lab import fetch_replication_titles as old

HOST = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
QUERY = '("protein"[Title] OR "proteins"[Title]) AND english[la] AND {period}[dp] AND medline[sb]'
QUARTERS = ("2008/01/01:2008/03/31", "2008/04/01:2008/06/30",
            "2008/07/01:2008/09/30", "2008/10/01:2008/12/31")
SIZE = 120


def encoded(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))+"\n").encode()


def save(path, raw):
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError("Different archived data for "+path.name)
    else:
        with path.open("xb") as fp:
            fp.write(raw)


def read(path):
    return json.loads(path.read_bytes())


def project(raw):
    """Retain only the identifier, title, provenance and descriptor identifiers."""
    out = []
    for article in xml.fromstring(raw).findall("PubmedArticle/MedlineCitation"):
        pid = article.findtext("PMID")
        title = article.find("Article/ArticleTitle")
        heading, qualified = set(), set()
        for term in article.findall("MeshHeadingList/MeshHeading"):
            key = term.find("DescriptorName")
            if key is None or not key.get("UI"):
                raise ValueError("Incomplete subject heading")
            if key.get("MajorTopicYN") == "Y":
                heading.add(key.get("UI"))
            if any(x.get("MajorTopicYN") == "Y" for x in term.findall("QualifierName")):
                qualified.add(key.get("UI"))
        out.append(dict(id=pid, title="".join(title.itertext()) if title is not None else "",
                        method=article.get("IndexingMethod", ""),
                        completed=int(article.findtext("DateCompleted/Year", "0")),
                        descriptors=sorted(heading), qualified=sorted(qualified)))
    return out


def fetch(folder, endpoint, params, parse):
    url = HOST+endpoint+".fcgi?"+urlencode(dict(db="pubmed", tool="VenusFactory2Bibliometrics", **params))
    for i in range(1, 5):
        time.sleep(.65 if i == 1 else 4*2**(i-1))
        event = dict(at=datetime.now(timezone.utc).isoformat(), endpoint=endpoint,
                     request=sha256(url.encode()).hexdigest(), attempt=i)
        try:
            with urlopen(url, timeout=75) as stream:
                raw = stream.read()
            value = parse(raw)
            event.update(response=sha256(raw).hexdigest(), projected=sha256(encoded(value)).hexdigest())
            return value
        except (OSError, ValueError, KeyError, xml.ParseError) as exc:
            event.update(error=type(exc).__name__, status=getattr(exc, "code", None))
            if i == 4 or event["status"] in (401, 403, 404):
                raise
        finally:
            with (folder/"metadata.jsonl").open("ab") as fp:
                fp.write(encoded(event))


def identity(folder):
    path = folder/"identifiers.json"
    if path.exists():
        return read(path)
    values = set()
    counts = {}
    for period in (*QUARTERS, "2008"):
        path_part = folder/(period[:7].replace("/", "-")+".json")
        limit = 0 if period == "2008" else 9999
        if not path_part.exists():
            params = dict(retmode="json", term=QUERY.format(period=period), retmax=limit)
            def select(raw):
                v = json.loads(raw)["esearchresult"]
                return dict(period=period, total=int(v["count"]), ids=v["idlist"])
            info = fetch(folder, "esearch", params, select)
            save(path_part, encoded(info))
        page = read(path_part)
        if (page["period"] != period or (limit and len(set(page["ids"])) != page["total"])
                or any(not x.isascii() or not x.isdecimal() or x.startswith("0") for x in page["ids"])):
            raise ValueError("Incomplete quarterly search")
        values.update(page["ids"])
        counts[period] = page["total"]
    if len(values) != counts["2008"]:
        raise ValueError(f"Quarterly union has {len(values)} IDs against {counts['2008']} annual records")
    identities = sorted(values, key=int)
    save(path, encoded(identities))
    return identities


def acquire(folder):
    folder.mkdir(parents=True, exist_ok=True)
    files = folder/"records"
    files.mkdir(exist_ok=True)
    ids = identity(folder)
    print(len(ids), "unique records", flush=True)
    pages = {}
    for start in range(0, len(ids), SIZE):
        group = ids[start:start+SIZE]
        path = files/f"{start//SIZE:04d}.json"

        def parse(raw):
            records = project(raw)
            if len(records) != len(group) or set(x["id"] for x in records) != set(group):
                raise ValueError("Missing returned identifier")
            return records

        if not path.exists():
            content = fetch(folder, "efetch", dict(id=",".join(group), retmode="xml"), parse)
            save(path, encoded(content))
        data = read(path)
        if len(data) != len(group) or {r["id"] for r in data} != set(group):
            raise ValueError("Identity mismatch")
        pages[path.name] = sha256(path.read_bytes()).hexdigest()
        if len(pages) % 20 == 0:
            print(len(pages), "completed pages", flush=True)
    save(folder/"records.json", encoded(dict(pages=pages, total=len(ids))))
    print("Finished", len(pages), "pages")


def exclusions(folder):
    directory = folder.parent/"replication-validation"
    blocked, titles = old.previous(directory)
    cache = old.Bibliography(directory, online=False)
    plan, docs = cache.cohort(blocked, titles)
    links = {s: cache.references(s) for s in plan["selected"]}
    inventory = read(Path(__file__).resolve().parents[2]/"docs/rsi/generator-inheritance/inventory.json")
    if (old.original._digest(plan) != inventory["cohort_sha256"]
            or old.original._digest([docs, links]) != inventory["source_sha256"]):
        raise ValueError("Replication inventory changed")
    ids, recent = old._blocked(blocked, docs, links)
    names = titles | recent
    save(folder/"exclusions.json", encoded(dict(ids=sorted(str(x) for x in ids), titles=sorted(names))))
    print("Historical identifiers and titles", len(ids), len(names))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--fetch", action="store_true")
    group.add_argument("--exclusions", action="store_true")
    opts = parser.parse_args()
    if opts.fetch:
        acquire(opts.folder)
    else:
        exclusions(opts.folder)
