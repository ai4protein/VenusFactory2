"""Pinned expert literature triage labels. All document text stays in a private cache."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
from http.client import HTTPException
import json
from pathlib import Path
import time
from urllib.request import urlopen

from scripts.evidence_lab import passage_panel as passage
from scripts.evidence_lab import fetch_mesh_records as api, fetch_passage_titles as pubmed


FILENAME = "greekc_triage_training_v02.tsv"
URL = f"https://zenodo.org/api/records/2562939/files/{FILENAME}/content"
DOI = "https://doi.org/10.5281/zenodo.2562939"
LICENSE = "CC-BY-4.0"
SHA256 = "c0a50da70064a851a4068a3bbecd633266c3de7040462e80212f281a5a02bd6a"
SIZE = 14_250_756
RECORDS = 12_604
PAGES = "9a98c2279b05b681c70fed8f0e6392efc315a54b4d52fa81481ab002eb459040"
TITLES = "e02a3ebb8cf8ee1108925a2307883c902f8c4a4ae29d2ac40bbb474ab0b8fc72"


def _history(folder):
    """Include both full passage rosters and all cached titles, even if unscored."""
    ids, names, previous = passage._history(folder.parent / "expert-validation")
    cache = folder.parent / "passage-validation"
    requested, earlier, hashes = set(), set(), {}
    for source, _ in passage.SOURCES.values():
        raw = (cache / source).read_bytes()
        hashes[source] = sha256(raw).hexdigest()
        if hashes[source] != passage.HASHES[source]:
            raise ValueError("Changed passage identifier inventory")
        topics = {t for t, _, _ in passage._lines(raw)}
        roster, current, _ = passage._roster(raw, topics, ids, earlier)
        requested.update(pid for group in roster.values() for pid in group)
        earlier.update(current)
    articles, pages = passage._titles(cache, requested)
    if pages != PAGES or passage._digest(articles) != TITLES:
        raise ValueError("Changed passage title inventory")
    ids.update(earlier)
    names.update(title for title in articles.values() if title)
    return ids, names, dict(prior=previous, passage_sha256=hashes, pages_sha256=PAGES,
                            passage_titles_sha256=TITLES, ids=len(ids), titles=len(names),
                            ids_sha256=passage._digest(sorted(ids)),
                            titles_sha256=passage._digest(sorted(names)))


def _verify(raw):
    if len(raw) != SIZE or sha256(raw).hexdigest() != SHA256:
        raise ValueError("Unexpected literature archive size or digest")


def _read(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Missing or indirect archive")
    data = path.read_bytes()
    _verify(data)
    return data


def fetch(folder: Path):
    """Fetch only the pinned public archive. Log every attempt, including failures."""
    folder.mkdir(parents=True, exist_ok=True)
    archive = folder / FILENAME
    log = folder / "requests.jsonl"
    if folder.is_symlink() or archive.is_symlink() or log.is_symlink():
        raise ValueError("Indirect cache location")
    if archive.exists():
        _read(archive)
        return
    for attempt in range(1, 4):
        event = dict(at=datetime.now(timezone.utc).isoformat(), url=URL, attempt=attempt)
        try:
            with urlopen(URL, timeout=90) as response:
                event["status"] = response.status
                raw = response.read(SIZE+1)
            event.update(size=len(raw), sha256=sha256(raw).hexdigest())
            if event["status"] != 200:
                raise ValueError("Unexpected response status")
            _verify(raw)
            with archive.open("xb") as fh:
                fh.write(raw)
            return
        except (OSError, HTTPException, ValueError) as exc:
            event["error"] = type(exc).__name__
            event.setdefault("status", getattr(exc, "code", None))
            if (attempt == 3 or archive.exists() or isinstance(exc, ValueError)
                    or event["status"] in {401, 403, 404}):
                raise
        finally:
            with log.open("a", encoding="utf8", newline="\n") as out:
                out.write(json.dumps(event, sort_keys=True)+"\n")
        time.sleep(2**attempt)


def _labels(folder):
    # Only the outer TSV columns matter. The middle field is neither a
    # separate title field nor needed to identify or classify a citation.
    labels = {}
    for line in _read(folder / FILENAME).splitlines():
        fields = line.split(b"\t")
        if len(fields) != 3 or fields[2] not in (b"0", b"1"):
            raise ValueError("Invalid archive schema or judgment")
        if not fields[0].isdigit() or fields[0].startswith(b"0"):
            raise ValueError("Invalid archive identifier")
        pid = fields[0].decode("ascii")
        if pid in labels:
            raise ValueError("Duplicate archive identifier")
        labels[pid] = int(fields[2])
    if len(labels) != RECORDS:
        raise ValueError("Unexpected archive count")
    return labels


def _missing(ids, titles):
    return dict(absent=sorted(ids - titles.keys(), key=int),
                empty=sorted((k for k, v in titles.items() if not v), key=int))


def historical(folder: Path) -> tuple[set[str], set[str]]:
    """All historical identifiers and all available normalized historical titles."""
    ids, names, _ = _history(folder)
    return ids, names


def _check_receipts(folder, ids, pages):
    """Bind each cached projection to its original successful request."""
    logfile = folder / "metadata.jsonl"
    if logfile.is_symlink() or not logfile.is_file():
        raise ValueError("Missing title request ledger")
    successful = set()
    for line in logfile.read_bytes().splitlines():
        event = json.loads(line, object_pairs_hook=passage.mesh._unique)
        if event["endpoint"] == "efetch" and "error" not in event:
            successful.add((event["request"], event["projected"]))
    ordered = sorted(ids, key=int)
    for start in range(0, len(ordered), passage.PAGE):
        params = dict(db="pubmed", tool="VenusFactory2Bibliometrics",
                      id=",".join(ordered[start:start+passage.PAGE]), retmode="xml")
        address = api.HOST + "efetch.fcgi?" + api.urlencode(params)
        key = sha256(address.encode("ascii")).hexdigest()
        if (key, pages[f"{start//passage.PAGE:04d}.json"]) not in successful:
            raise ValueError("Title request and projection disagree")


def _cache(folder, ids):
    titles, pages = passage._titles(folder, ids)
    manifest = passage._json(folder / "pages.json")
    if passage._digest(manifest) != pages:
        raise ValueError("Changed title manifest")
    _check_receipts(folder, ids, manifest)
    missing = _missing(ids, titles)
    if passage._json(folder / "missing.json") != missing:
        raise ValueError("Missing-title inventory mismatch")
    for pid in missing["absent"]:
        titles[pid] = ""
    return titles, pages, missing


def all_titles(folder: Path) -> dict[str, str]:
    """All archive PMIDs including missing titles. Never issue a request."""
    titles, _, _ = _cache(folder, set(_labels(folder)))
    return titles


def prepare(folder: Path) -> tuple[list[tuple[str, str, int]], dict]:
    """Read the complete cache, exclude prior documents and return the ordered panel."""
    labels = _labels(folder)
    titles, pages, missing = _cache(folder, set(labels))
    prior, names, history = _history(folder)
    # Count all aliases before any exclusions. An otherwise ineligible copy
    # disqualifies every matching title in this archive.
    frequency = Counter(title for title in titles.values() if title)
    removed = dict(prior_id=0, missing=0, prior_title=0, alias=0)
    rows = []
    for pid, title in titles.items():
        if pid in prior:
            removed["prior_id"] += 1
        elif not title:
            removed["missing"] += 1
        elif title in names:
            removed["prior_title"] += 1
        elif frequency[title] != 1:
            removed["alias"] += 1
        else:
            rows.append((pid, title, labels[pid]))
    rows.sort(key=lambda row: sha256(f"vf-review-triage-order|{row[0]}".encode("ascii")).digest())
    if len(rows) + sum(removed.values()) != len(labels):
        raise ValueError("Unbalanced review archive")
    meta = dict(source=DOI, url=URL, license=LICENSE, source_sha256=SHA256, source_bytes=SIZE,
                title_source=api.HOST+"efetch.fcgi", pages_sha256=pages,
                titles_sha256=passage._digest(titles), missing_sha256=passage._digest(missing),
                absent=len(missing["absent"]), empty=len(missing["empty"]),
                records=len(labels), history=history, removed=removed, eligible=len(rows),
                order_sha256=passage._digest([p for p, _, _ in rows]),
                rows_sha256=passage._digest(rows))
    return rows, meta


def fetch_titles(folder: Path):
    """Fetch titles only, in one numerically ordered pass with resumable pages."""
    ids = sorted(_labels(folder), key=int)
    directory = folder / "titles"
    directory.mkdir(exist_ok=True)
    if directory.is_symlink() or (folder / "metadata.jsonl").is_symlink():
        raise ValueError("Indirect title cache")
    pages = {}
    for start in range(0, len(ids), passage.PAGE):
        batch = ids[start:start+passage.PAGE]
        path = directory / f"{start//passage.PAGE:04d}.json"
        if not path.exists():
            time.sleep(.4)
            data = api.fetch(folder, "efetch", dict(id=",".join(batch), retmode="xml"),
                             pubmed.projection)
            if not set(data) <= set(batch):
                raise ValueError("Unrequested citation")
            api.save(path, api.encoded(data))
        page = passage._json(path)
        if (not isinstance(page, dict) or not page.keys() <= set(batch)
                or any(type(v) is not str for v in page.values())):
            raise ValueError("Invalid cached title page")
        pages[path.name] = sha256(path.read_bytes()).hexdigest()
        if len(pages) % 10 == 0:
            print("Checked", len(pages), "title pages", flush=True)
    _check_receipts(folder, ids, pages)
    api.save(folder / "pages.json", api.encoded(pages))
    titles, _ = passage._titles(folder, set(ids))
    missing = _missing(set(ids), titles)
    api.save(folder / "missing.json", api.encoded(missing))
    print("Checked", len(ids), "records,", len(pages), "pages,",
          len(missing["absent"]), "absent,", len(missing["empty"]), "empty", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--fetch", action="store_true")
    group.add_argument("--titles", action="store_true")
    args = parser.parse_args()
    if args.fetch:
        fetch(args.folder)
    else:
        fetch_titles(args.folder)
