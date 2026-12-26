"""Exclude prior literature cohorts using publication IDs only.

The checked-in intersection can be verified with RELISH v1 alone.
Full reconstruction also requires the historical article inventories.
"""
from __future__ import annotations

import argparse
import csv
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re

from . import fetch_relish

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "docs/rsi/decision-memory/exclusions.json"
PRIOR_SHA256 = "66013910de10a0548afd3f27b6e1dd16002610fe24a35c39aef5386fd22cf9c1"
RELISH_IDS_SHA256 = "7b168998e27cbfcfed6f3f74db0969f22d2ce3abf39a5658aa0761540181cf6d"
INTERSECTION_SHA256 = "9f9ac56307074d537dbd9b450debe9915295d39afd8b304e83caa81eb54e88a8"
PRIOR_STUDIES = (
    "src/agent/scientist/evidence_lab/data", "docs/rsi/evidence-lab/external",
    "docs/rsi/feedback-study", "docs/rsi/feedback-study/reserve", "docs/rsi/decision-study",
    "docs/rsi/decision-study/transfer", "docs/rsi/decision-study/challenge",
)


def _number(value):
    if type(value) not in (int, str) or not re.fullmatch(r"[0-9]+", str(value)) or int(value) <= 0:
        raise ValueError("Invalid PubMed identifier")
    return int(value)


def _digest(ids):
    return sha256("".join(f"{i}\n" for i in sorted(ids)).encode("ascii")).hexdigest()


def _hash(pid):
    return sha256(str(pid).encode("ascii")).hexdigest()


def _identifiers(rows):
    # Flatten all lists without using membership in any specific rating category.
    seeds = {_number(row["pmid"]) for row in rows}
    candidates = {_number(pid) for row in rows for group in row["response"].values() for pid in group}
    return seeds, candidates


def _summary(ids):
    return dict(unique=len(ids), sha256=_digest(ids))


def _record(rows, sources):
    seeds, candidates = _identifiers(rows)
    universe = seeds | candidates
    previous = set().union(*sources.values())
    common = universe & previous
    return dict(
        archive_sha256=fetch_relish.CHECKSUM, prior=_summary(previous), inventory=_summary(universe),
        seed_overlap=len(seeds & previous), candidate_overlap=len(candidates & previous),
        sources={k: dict(**_summary(ids), common=len(universe & ids)) for k, ids in sources.items()},
        excluded=sorted(_hash(i) for i in common),
    )


def _recover(rows, manifest, prior_sha, relish_sha, intersection_sha):
    seeds, candidates = _identifiers(rows)
    universe = seeds | candidates
    if (_digest(universe) != relish_sha or _summary(universe) != manifest["inventory"]
            or manifest["archive_sha256"] != fetch_relish.CHECKSUM
            or manifest["prior"]["sha256"] != prior_sha):
        raise ValueError("Different article inventory")
    ordered = manifest["excluded"]
    if type(ordered) != list or ordered != sorted(set(ordered)) or _digest(ordered) != intersection_sha:
        raise ValueError("Changed exclusion list")
    hashes = set(ordered)
    common = {x for x in universe if _hash(x) in hashes}
    if (len(common) != len(ordered) or len(common & seeds) != manifest["seed_overlap"]
            or len(common & candidates) != manifest["candidate_overlap"]):
        raise ValueError("Inconsistent exclusion coverage")
    return {str(i) for i in common}


def excluded(rows):
    """Return canonical PMID strings from the complete, verified RELISH row list."""
    manifest = json.loads(MANIFEST.read_bytes())
    return _recover(rows, manifest, PRIOR_SHA256, RELISH_IDS_SHA256, INTERSECTION_SHA256)


def _bioasq(path):
    from . import attribution_corpus as data
    for name, expected in data.HASHES.items():
        if sha256((path / name).read_bytes()).hexdigest() != expected:
            raise ValueError(f"Source digest mismatch for {name}")
    found = set()
    for name, field, opener in ((data.QUESTIONS, "gold", open), (data.RANKINGS, "candidates", gzip.open)):
        with opener(path / name, "rt", encoding="utf8") as fh:
            for row in map(json.loads, fh):
                for paper in row[field]:
                    value = data._keys(dict(pmid=paper["pmid"], doi="", title=""))[0]
                    if value:
                        found.add(_number(value))
    return found


def _previous(output):
    from . import collect, screen_2019_corpus as clef, screen_exclusions as sy

    base = output / "screening-validation"
    external = base / "clef-external"
    pinned = (external / clef.EXCLUDED).read_bytes()
    if sha256(pinned).hexdigest() != sy.PMID_SHA256:
        raise ValueError("Incorrect SYNERGY+ list")
    sources = dict(synergy={_number(line) for line in pinned.decode("ascii").splitlines()},
                   bioasq=_bioasq(base / "elicit"))
    for name in (*clef.OLD.values(), *clef.QRELS.values()):
        with (external / name).open(encoding="ascii") as fh:
            sources["clef/" + name] = {_number(line.split()[2]) for line in fh if line.strip()}
    for name in collect.PRIOR:
        with (output / name).open(encoding="utf8") as fh:
            sources[name] = {_number(row["pmid"]) for row in map(json.loads, fh)}
    for folder in PRIOR_STUDIES:
        name = folder + "/records.csv"
        with (ROOT / name).open(encoding="utf8", newline="") as fh:
            ids = set()
            for row in csv.DictReader(fh):
                if not row["id"].startswith("MED/"):
                    raise ValueError("Not a MED record")
                ids.add(_number(row["id"][4:]))
            sources[name] = ids
    return sources


def rebuild(rows, output):
    record = _record(rows, _previous(output))
    _recover(rows, record, PRIOR_SHA256, RELISH_IDS_SHA256, INTERSECTION_SHA256)
    data = (json.dumps(record, sort_keys=True, indent=2) + "\n").encode("ascii")
    try:
        with MANIFEST.open("xb") as fh:
            fh.write(data)
    except FileExistsError:
        if MANIFEST.read_bytes().replace(b"\r\n", b"\n") != data:
            raise ValueError("Archived exclusions differ") from None


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="Folder containing RELISH_v1.json.gz")
    parser.add_argument("--rebuild", type=Path, help="Parent of prior inventories, normally the output directory")
    opts = parser.parse_args()
    records = fetch_relish.load(opts.directory)
    if opts.rebuild:
        rebuild(records, opts.rebuild)
    print("Verified overlapping publication identifiers", len(excluded(records)))
