"""Snapshot validation and publication-year splits."""

import hashlib
import json
from pathlib import Path

import numpy as np

from .inference import DOMAINS
from .policy import basis

PROTOCOL = Path(__file__).resolve().parents[4] / "docs/rsi/REVIEW_RQ34.md"


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def snapshot(folder, *, reveal=False):
    blob = (folder / "records.jsonl").read_bytes()
    fingerprint = hashlib.sha256(blob).hexdigest()
    if f"Records SHA-256 `{fingerprint}`" not in PROTOCOL.read_text(encoding="utf8"):
        raise ValueError("Snapshot digest mismatch")
    groups = {d: [] for d in DOMAINS}
    seen = set()
    for line in blob.splitlines():
        r = json.loads(line)
        if r["year"] >= 2020 and not reveal:
            r["review"] = None
        keys = {(k, r[k]) for k in ("title_id", "doi", "pmid") if r[k]}
        if seen & keys or not r["pmid"].isdigit() or not r["journal"] or not 2000 <= r["year"] <= 2024:
            raise ValueError("Duplicate or invalid citation")
        seen.update(keys)
        if (r["year"] < 2020 or reveal) and r["review"] not in (0, 1):
            raise ValueError("Publication type missing")
        groups[r["domain"]].append(r)
    return groups


def prepare(domain, records):
    rows = sorted(records, key=lambda r: (r["year"], r["pmid"]))
    years = np.array([r["year"] for r in rows])
    fit = years <= 2009
    if any(r["review"] is not None for r in rows if r["year"] >= 2020):
        raise ValueError("Unmasked holdout")
    design = basis(
        np.array([r["x"] for r in rows], dtype=float),
        np.array([r["review"] for r in rows[: int(fit.sum())]], dtype=float),
    )
    roster = {"fit": [r["pmid"] for r in rows[: int(fit.sum())]]}

    def block(label, mask):
        ix = np.flatnonzero(mask)
        subset = [rows[i] for i in ix]
        journals, ids, sizes = np.unique([r["journal"] for r in subset], return_inverse=True, return_counts=True)
        if len(journals) < 2 or years[ix].max() >= 2020:
            raise ValueError("Empty, undersized or leaking block")
        roster[label] = [r["pmid"] for r in subset]
        return design[ix], np.array([r["review"] for r in subset], dtype=float), ids, sizes

    calibration = block("calibration", (years >= 2010) & (years <= 2011))
    rounds = []
    for year in range(2013, 2020, 2):

        def rank(journal, year=year):
            return hashlib.sha256(f"review-v4/{domain}/{year}/{journal}".encode()).hexdigest()

        journals = sorted({r["journal"] for r in rows if r["year"] == year}, key=rank)
        first = set(journals[: len(journals) // 2])
        gate = np.array([r["journal"] in first for r in rows])
        rounds.append(
            {
                "learn": block(f"{year - 1}-learn", years == year - 1),
                "gate": block(f"{year}-gate", (years == year) & gate),
                "audit": block(f"{year}-audit", (years == year) & ~gate),
            }
        )
    ix = sorted(np.flatnonzero(years >= 2020), key=lambda i: rows[i]["pmid"])
    roster["test"] = [rows[i]["pmid"] for i in ix]
    if not ix or sum(map(len, roster.values())) != len(rows):
        raise ValueError("Incomplete partition")
    return {"calibration": calibration, "rounds": rounds}, design[ix], roster
