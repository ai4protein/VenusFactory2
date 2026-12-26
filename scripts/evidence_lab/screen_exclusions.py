"""Rebuild the PMID exclusion list offline from the entire SYNERGY+ release.

From the repository root, run
    python -B -m scripts.evidence_lab.screen_exclusions --raw ../screening-validation/raw \
        --output ../screening-validation/clef-external/synergy_excluded_pmid.txt

Omit --output for a count and digest check only. The CLI checks the pinned
release before writing and verifies existing output without replacing it.
All reviews, including ineligible ones, contribute identifiers. The locked
list preserves nine zero-padded PMIDs. Compare as integers for joins. Missing PMIDs,
other identifiers and source-review overlap require separate checks. Absence
from this file alone cannot establish independence between datasets.
"""
from __future__ import annotations

import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
from zipfile import ZipFile


PMID_SHA256 = "8e089b8db1459020d9b603ee1b8bfa49b10a8d59cd3c5707d504bb393949a558"
PMID = re.compile(r"(?:https?://(?:pubmed\.ncbi\.nlm\.nih\.gov|www\.ncbi\.nlm\.nih\.gov/pubmed)/)?"
                  r"(0*[1-9][0-9]*)(?:\.0)?/?", re.I)
WORK = re.compile(r"(?:https?://openalex\.org/)?(W[0-9]+)/?", re.I)
# In this release each JSON member is an array of works with flat ids objects.
# Decode those identifier maps only. No record text is decoded or exported.
IDS = re.compile(rb'"ids"\s*:\s*(\{[^{}]*\})')


def _pmid(value):
    if value is None or value == "":
        return None
    match = PMID.fullmatch(str(value).strip())
    if not match:
        raise ValueError("Unrecognized PMID format")
    return match[1]


def _archive_pmids(path: Path):
    with ZipFile(path) as archive:
        for entry in archive.infolist():
            if not entry.filename.endswith(".json"):
                continue
            for match in IDS.finditer(archive.read(entry)):
                identifiers = json.loads(match[1])
                if not WORK.fullmatch(identifiers.get("openalex") or ""):
                    raise ValueError("Expected a work identifier in the archive")
                yield _pmid(identifiers.get("pmid"))


def extract(raw: Path) -> tuple[set[str], dict]:
    """Return the union, retaining label-only IDs and archive-only IDs alike."""
    labels, works = set(), set()
    stats = dict(reviews=0, archives=0, label_rows=0, work_rows=0)
    for path in sorted(raw.glob("*/labels.csv")):
        volumes = sorted(path.parent.glob("works_*.zip"))
        if not volumes:
            raise ValueError("Missing review archive")
        stats["reviews"] += 1
        with path.open(encoding="utf-8-sig", newline="") as stream:
            rows = csv.reader(stream)
            column = next(rows).index("pmid")
            for row in rows:
                stats["label_rows"] += 1
                if pmid := _pmid(row[column]):
                    labels.add(pmid)
        for volume in volumes:
            stats["archives"] += 1
            for pmid in _archive_pmids(volume):
                stats["work_rows"] += 1
                if pmid:
                    works.add(pmid)
    if not labels and not works:
        raise ValueError("No PMID sources found")
    stats.update(label_pmids=len(labels), work_pmids=len(works),
                 label_only=len(labels - works), work_only=len(works - labels))
    return labels | works, stats


def rebuild(raw: Path, output: Path | None = None) -> dict:
    pmids, stats = extract(raw)
    data = ("\n".join(sorted(pmids)) + "\n").encode("ascii")
    stats.update(pmids=len(pmids), sha256=sha256(data).hexdigest())
    if (stats["reviews"], stats["archives"], stats["label_rows"], stats["work_rows"]) != (
            119, 121, 494338, 494201) or stats["sha256"] != PMID_SHA256:
        raise ValueError("Release counts or PMID digest differ from the locked inventory")
    if output is not None:
        if output.exists():
            if output.read_bytes() != data:
                raise ValueError("Existing PMID list differs from the reconstructed bytes")
        else:
            output.parent.mkdir(parents=True, exist_ok=True)
            with output.open("xb") as stream:
                stream.write(data)
    return stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    print(json.dumps(rebuild(args.raw, args.output), sort_keys=True))


if __name__ == "__main__":
    main()
