"""Retrieve public article metadata for the RELISH v1 bibliographic transfer test.

Run on a local research workstation only. No credentials, abstracts, manuscript
content or model requests. Metadata files stay outside version control.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import gzip
from hashlib import sha256
import json
from pathlib import Path
import threading
import time
from urllib.parse import urlencode
from urllib.request import urlopen

from .attribution_corpus import SCREEN, _normal

RELISH = "RELISH_v1.json.gz"
CHECKSUM = "1c592f487af7e0b5ca3113a1ea8f49662135efd90cbd3b28da5712f4b351986a"
RELEASE = "https://ndownloader.figshare.com/files/14376173"
API = "https://www.ebi.ac.uk/europepmc/webservices/rest/search?"
BATCH = 150


def stamp():
    return datetime.now(timezone.utc).isoformat()


def load(path):
    data = (path/RELISH).read_bytes()
    if sha256(data).hexdigest() != CHECKSUM:
        raise ValueError("Unrecognized source")
    rows = json.loads(gzip.decompress(data))
    for r in rows:
        if set(r["response"]) != {"relevant", "partial", "irrelevant"}:
            raise ValueError("Unexpected classes")
        ids = [str(x) for values in r["response"].values() for x in values]
        if len(ids) != 60 or not all(x.isascii() and x.isdecimal() for x in [r["pmid"], *ids]):
            raise ValueError("Unexpected identifier or candidate count")
    return rows


def select(rows, articles):
    return {r["pmid"] for r in rows if SCREEN.search(_normal(articles.get(r["pmid"], "")))}


def parse(data, expected):
    result = {}
    if data["hitCount"] != len(data["resultList"]["result"]):
        raise ValueError("Unexpected pagination")
    for row in data["resultList"]["result"]:
        pmid = row["id"]
        if pmid not in expected or pmid in result or row.get("source") != "MED":
            raise ValueError("Unexpected or duplicate article")
        title = row.get("title") or ""
        if type(title) is not str:
            raise ValueError("Malformed title")
        result[pmid] = title
    return result


def read_page(path, group):
    record = json.loads(path.read_bytes())
    if (record["requested"] != group or not set(record["titles"]) <= set(group)
            or not all(type(t) is str for t in record["titles"].values())):
        raise ValueError("Changed cache record")
    return record["titles"]


def pages(path, ids, *, online=False):
    bank = path/"metadata"
    guard = threading.Lock()
    last = [-1.]
    if online:
        bank.mkdir(exist_ok=True)

    def event(**fields):
        with guard, (path/"events.jsonl").open("a", encoding="utf8", newline="\n") as log:
            log.write(json.dumps(dict(time=stamp(), **fields), sort_keys=True)+"\n")

    def one(group):
        key = sha256(",".join(group).encode()).hexdigest()
        target = bank/(key+".json")
        if target.exists() or not online:
            return read_page(target, group)
        query = "SRC:MED AND ("+" OR ".join("EXT_ID:"+x for x in group)+")"
        url = API+urlencode(dict(query=query, pageSize=len(group), resultType="lite", format="json"))
        for trial in range(4):
            with guard:
                time.sleep(max(0, last[0]+.85-time.monotonic()))
                last[0] = time.monotonic()
            try:
                with urlopen(url, timeout=55) as response:
                    payload = response.read()
                titles = parse(json.loads(payload), group)
            except (OSError, ValueError, KeyError) as exc:
                event(page=key, attempt=trial, failure=type(exc).__name__, status=getattr(exc, "code", None))
                if trial == 3:
                    raise
                time.sleep(4 * 2**trial)
                continue
            obj = dict(time=stamp(), requested=group, titles=titles,
                       response_sha256=sha256(payload).hexdigest())
            with target.open("x", encoding="utf8", newline="\n") as fh:
                json.dump(obj, fh, sort_keys=True, ensure_ascii=False)
                fh.write("\n")
            event(page=key, attempt=trial, returned=len(titles), requested=len(group))
            return titles

    ordered = sorted(set(ids))
    chunks = [ordered[i:i+BATCH] for i in range(0, len(ordered), BATCH)]
    seen = {}
    with ThreadPoolExecutor(max_workers=3) as pool:
        for i, values in enumerate(pool.map(one, chunks), 1):
            seen.update(values)
            if online and (not i % 25 or i == len(chunks)):
                print("Metadata pages", i, "/", len(chunks), flush=True)
    return seen


def metadata(path, *, online=False):
    if online:
        path.mkdir(parents=True, exist_ok=True)
        if not (path/RELISH).exists():
            raw = urlopen(RELEASE, timeout=90).read()
            if sha256(raw).hexdigest() != CHECKSUM:
                raise ValueError("Wrong archive")
            with (path/RELISH).open("xb") as stream:
                stream.write(raw)
    rows = load(path)
    seeds = {r["pmid"] for r in rows}
    articles = pages(path, seeds, online=online)
    eligible = select(rows, articles)
    candidates = {str(x) for r in rows if r["pmid"] in eligible for v in r["response"].values() for x in v}
    if online:
        print("Inventory", len(rows), len(seeds), len(eligible), len(candidates), flush=True)
    articles.update(pages(path, candidates - seeds, online=online))
    return rows, articles


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("--fetch", action="store_true")
    opts = parser.parse_args()
    records, names = metadata(opts.path, online=opts.fetch)
    print("Records, returned IDs, populated titles, eligible seed IDs", len(records), len(names),
          sum(bool(t) for t in names.values()), len(select(records, names)))
