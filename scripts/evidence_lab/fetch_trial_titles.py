"""Local acquisition of a bibliographic citation inventory. Never retrieves paper content."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
from threading import Lock
import time
from urllib.parse import urlencode
from urllib.request import urlopen

from scripts.evidence_lab import attribution_corpus as titles, trec_inventory as previous

BASE = "https://www.ebi.ac.uk/europepmc/webservices/rest/"
QUERY = 'SRC:MED AND PUB_TYPE:"Review" AND (TITLE:protein OR TITLE:proteins) AND FIRST_PDATE:[2025-01-01 TO 2025-12-31] AND OPEN_ACCESS:Y'
LIMIT = 600
DELAY = .75
OLD = "771e1d257201baae6d16f32b2813ff31aa0dffc7853b2b3d428a07a6c38a7ce9"


def sha(value):
    return sha256(value.encode()).hexdigest()


def save(path, value):
    with path.open("x", encoding="utf8", newline="\n") as fp:
        fp.write(json.dumps(value, sort_keys=True, ensure_ascii=False)+"\n")


def read(path):
    return json.loads(path.read_bytes())


def prior(folder):
    old = folder.parent/"memory-validation/trec05"
    ids = previous._exclude(old, folder.parent)
    ids |= {int(pid) for _, pid in previous._pairs(previous._source(old, previous.QRELS))}
    v = (folder/"04.qrels.txt").read_bytes()
    if sha256(v).hexdigest() != OLD:
        raise ValueError("Old inventory changed")
    ids |= {int(line.split()[2]) for line in v.splitlines() if line.strip()}
    return ids


def select(pages, earlier):
    docs = [item for page in pages for item in page["items"]]
    if len({item["id"] for item in docs}) != len(docs) or any(page["hits"] != len(docs) for page in pages):
        raise ValueError("Search changed during enumeration")
    eligible = {}
    for row in docs:
        i = row["id"]
        value = titles._normal(row["title"])
        if (row["source"] == "MED" and i.isascii() and i.isdigit() and str(int(i)) == i
                and int(i) not in earlier and row["hasReferences"] == "Y" and row["isOpenAccess"] == "Y"
                and row["firstPublicationDate"].startswith("2025-")
                and {"protein", "proteins"} & set(value.split())):
            eligible[i] = value
    # Retain at most one seed for any normalized title, using a reproducible ordering.
    unique = {}
    for i in sorted(eligible, key=lambda k: sha("vf-trial-seed|"+k)):
        unique.setdefault(eligible[i], i)
    if len(unique) < LIMIT:
        raise ValueError("Insufficient open reviews")
    return dict(hits=len(docs), eligible=len(eligible), unique=len(unique), query=QUERY,
                selected=list(unique.values())[:LIMIT])


def parse(data, references):
    hits = data["hitCount"]
    if type(hits) is not int or hits < 0:
        raise ValueError("Invalid page size")
    if references:
        items = data.get("referenceList", {}).get("reference", [])
        keys = ("id", "source", "title")
    else:
        items = data["resultList"]["result"]
        keys = ("id", "source", "title", "firstPublicationDate", "isOpenAccess", "hasReferences")
    if len(items) > 1000 or any(type(row.get(k) or "") is not str for row in items for k in keys):
        raise ValueError("Invalid bibliographic metadata")
    return dict(hits=hits, items=[{k: row.get(k) or "" for k in keys} for row in items],
                cursor=None if references else data.get("nextCursorMark"))


class Bibliography:
    def __init__(self, folder, online=False):
        self.root = folder
        self.online = online
        self.guard = Lock()
        self.last = 0.

    def page(self, endpoint, params, path):
        url = BASE+endpoint+"?"+urlencode(dict(**params, format="json", pageSize=1000))
        if path.is_file() or not self.online:
            record = read(path)
            if record["url"] != sha(url):
                raise ValueError("Page identity changed")
            return record
        for attempt in range(1, 5):
            with self.guard:
                time.sleep(max(0, self.last+DELAY-time.monotonic()))
                self.last = time.monotonic()
            event = dict(request=sha(url), attempt=attempt, at=datetime.now(timezone.utc).isoformat())
            try:
                with urlopen(url, timeout=40) as stream:
                    raw = stream.read()
                record = parse(json.loads(raw), endpoint != "search")
            except (OSError, KeyError, ValueError) as exc:
                self.log(dict(event, error=type(exc).__name__, status=getattr(exc, "code", None)))
                if attempt == 4:
                    raise
                time.sleep(3*2**attempt)
                continue
            record.update(url=sha(url), body=sha256(raw).hexdigest())
            save(path, record)
            self.log(dict(event, returned=len(record["items"]), body=record["body"]))
            return record

    def log(self, event):
        with self.guard, (self.root/"retrieval.jsonl").open("a", encoding="utf8", newline="\n") as fp:
            fp.write(json.dumps(event, sort_keys=True)+"\n")

    def reviews(self):
        cursor, count, pages = "*", 0, []
        for i in range(20):
            record = self.page("search", dict(query=QUERY, cursorMark=cursor, resultType="lite"),
                               self.root/f"search-{i}.json")
            pages.append(record)
            count += len(record["items"])
            if count == record["hits"]:
                return pages
            cursor = record["cursor"]
            if not cursor or count > record["hits"]:
                break
        raise ValueError("Incomplete review inventory")

    def references(self, i):
        papers = []
        for page in range(1, 21):
            entry = self.page("MED/"+i+"/references", dict(page=page), self.root/"refs"/f"{i}-{page}.json")
            papers.extend(entry["items"])
            if len(papers) == entry["hits"]:
                return papers
            if len(papers) > entry["hits"] or not entry["items"]:
                break
        raise ValueError("Incomplete bibliography")

    def collect(self):
        pages = self.reviews()
        cohort = select(pages, prior(self.root))
        plan = self.root/"cohort.json"
        if self.online and not plan.exists():
            save(plan, cohort)
        if read(plan) != cohort:
            raise ValueError("Changed seeds")
        if self.online:
            (self.root/"refs").mkdir(exist_ok=True)
        print("Found, eligible, unique, sampled", *(cohort[k] for k in ("hits","eligible","unique")),
              len(cohort["selected"]), flush=True)
        with ThreadPoolExecutor(max_workers=4) as pool:
            for n, _ in enumerate(pool.map(self.references, cohort["selected"]), 1):
                if n % 50 == 0:
                    print("Retrieved bibliographies", n, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--fetch", action="store_true")
    opts = p.parse_args()
    Bibliography(opts.folder, opts.fetch).collect()
