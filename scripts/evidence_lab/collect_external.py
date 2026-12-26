"""Collect an independent literature metadata holdout using the first-wave sampling protocol."""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlencode

if __package__:
    from . import collect as base
else:
    import collect as base

FIELDS = {
    "mass_spectrometry": "mass spectrometry",
    "cell_biology": "cell biology",
    "computational_biology": "computational biology",
}
YEARS = range(2022, 2026)
BATCH = 120
DEST = base.ROOT / "docs/rsi/evidence-lab/external"


def first_wave():
    manifest = json.loads((base.DATA / "provenance.json").read_text(encoding="utf8"))
    content = (base.DATA / "records.csv").read_bytes()
    if base.digest(content) != manifest["sha256"]:
        raise ValueError("First-wave checksum mismatch")
    ids = [r["id"].removeprefix("MED/") for r in csv.DictReader(io.StringIO(content.decode()))]
    if len(ids) != len(set(ids)) or len(ids) != manifest["rows"] or not all(re.fullmatch("[0-9]+", i) for i in ids):
        raise ValueError("Invalid first-wave identifiers")
    return ids, manifest


def lite(query, size):
    url = base.API + "?" + urlencode({"query": query, "format": "json", "resultType": "lite", "pageSize": size})
    log = []
    response, sha = base.fetch(url, log)
    candidates = response["resultList"]["result"]
    detail = {
        "utc": base.now(),
        "response_sha256": sha,
        "hits": response["hitCount"],
        "received": len(candidates),
    }
    time.sleep(0.8)
    return detail, candidates, log


def lookup(batch):
    """Recover only the deduplication keys. Never use the refreshed labels or save raw records."""
    detail, rows, log = lite("SRC:MED AND EXT_ID:(" + " OR ".join(batch) + ")", len(batch))
    if len(rows) != len(batch) or {row["id"] for row in rows} != set(batch):
        raise ValueError("Incomplete PMID lookup")
    keys = set()
    for row in rows:
        if row["source"] != "MED" or row["pmid"] != row["id"] or not row.get("title"):
            raise ValueError("Unusable PMID lookup")
        normal = re.sub(r"\W+", "", row["title"].strip().casefold())
        keys.update(base.keyset(row["id"], row.get("doi"), base.digest(normal.encode())))
    return keys, detail, log


def page(stratum):
    year, field = stratum
    query = f'SRC:MED AND PUB_YEAR:{year} AND TITLE_ABS:"{FIELDS[field]}"'
    detail, rows, log = lite(query, base.PAGE_SIZE)
    return {**detail, "year": year, "field": field, "query": query}, rows, log


def collect(prior_root, out):
    if out.exists() and any(out.iterdir()):
        raise FileExistsError("Use a fresh directory")
    ids, wave = first_wave()
    previous, prior = base.exclusions(prior_root)
    if prior != wave["previous_samples"]:
        raise ValueError("Reference corpora changed")
    previous.update(("pmid", pid) for pid in ids)
    meta = {
        "source": "Europe PMC",
        "url": base.API,
        "started_utc": base.now(),
        "purpose": "Frozen-policy descriptive transfer check on previously unselected records",
        "fields": FIELDS,
        "years": list(YEARS),
        "target_per_stratum": base.TAKE,
        "page_size": base.PAGE_SIZE,
        "previous_samples": prior,
        "first_wave": {
            "path": (base.DATA / "records.csv").relative_to(base.ROOT).as_posix(),
            "sha256": wave["sha256"],
            "rows": len(ids),
            "lookup": "SRC:MED AND EXT_ID:(PMIDs joined by OR), lite, sequential batches in first-wave file order",
            "batch_size": BATCH,
            "queries": [],
        },
        "sampling": (
            "First lite search page per query in default Europe PMC order. Sort by SHA-256 of decimal PMID. "
            "Deduplicate in ascending year and then mass_spectrometry, cell_biology, computational_biology order. "
            "Exclude shared PMID, nonempty lowercased DOI and normalised title hash against all three prior "
            "corpora, the first wave and earlier retained rows before applying the quota. No ranking by outcome."
        ),
        "definitions": wave["definitions"],
        "limitations": [
            *wave["limitations"],
            "Independent article identities do not imply independent years, journals, authors or biological topics.",
            "First-wave DOIs and title hashes were recovered by PMID from the current index and may have changed.",
            "This is a retrospective evaluation on new search terms. Publication years overlap the first wave.",
        ],
        "pages": [],
        "request_failures": [],
    }
    strata = [(year, field) for year in YEARS for field in FIELDS]
    batches = [ids[i : i + BATCH] for i in range(0, len(ids), BATCH)]
    seen = set()
    rows = []
    with ThreadPoolExecutor(max_workers=3) as workers:
        for keys, detail, log in workers.map(lookup, batches):
            previous.update(keys)
            meta["first_wave"]["queries"].append(detail)
            meta["request_failures"].extend(log)
        print("Verified first-wave lookups", len(ids), flush=True)
        for detail, candidates, log in workers.map(page, strata):
            field, year = detail["field"], detail["year"]
            meta["request_failures"].extend(log)
            kept, excluded = base.select(candidates, field, year, previous, seen)
            rows.extend(kept)
            meta["pages"].append({**detail, "retained": len(kept), "exclusions": excluded})
            print(year, field, len(kept), flush=True)

    raw = io.StringIO()
    writer = csv.DictWriter(raw, fieldnames=base.COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    content = raw.getvalue().encode()
    meta.update(sha256=base.digest(content), rows=len(rows), snapshot_utc=base.now())
    out.mkdir(parents=True, exist_ok=True)
    with (out / "records.csv").open("xb") as f:
        f.write(content)
    with (out / "provenance.json").open("x", encoding="utf8", newline="\n") as f:
        json.dump(meta, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(meta["sha256"], len(rows))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--prior-root", type=Path, required=True)
    cli.add_argument("--out", type=Path, default=DEST)
    args = cli.parse_args()
    collect(args.prior_root, args.out)
