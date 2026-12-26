"""Freeze a second 2025 sample using the six established indexing queries, without outcome analysis."""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

if __package__:
    from . import collect_feedback as panel
else:
    import collect_feedback as panel

DEST = panel.DEST / "reserve"
SNAPSHOT = "64579ecd59deb5f285280c1b93f5c877d7dd2e5a7cc58a6c5e131e877e7ae6fd"
YEAR = 2025
TAKE = 50
BATCH = panel.external.BATCH


def references(prior_root):
    previous, prior, ids = panel.previous_samples(prior_root)
    source = json.loads((panel.DEST / "provenance.json").read_bytes())
    path = panel.DEST / "records.csv"
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    if source["sha256"] != SNAPSHOT or panel.base.digest(raw) != SNAPSHOT or source["previous_samples"] != prior:
        raise ValueError("Previous snapshot identity mismatch")
    if source["panels"] != panel.PANELS or source["page_size"] != panel.base.PAGE_SIZE:
        raise ValueError("Query protocol changed")
    # Only prior MED identifiers are used for deduplication lookups.
    reader = csv.DictReader(io.StringIO(raw.decode()))
    pids = [r["id"] for r in reader]
    if reader.fieldnames != panel.COLUMNS or len(pids) != source["rows"] or len(pids) != 6600:
        raise ValueError("Unexpected previous sample")
    if not all(re.fullmatch("MED/[1-9][0-9]*", x) for x in pids):
        raise ValueError("Invalid prior MED identifier")
    extra = {("pmid", x[4:]) for x in pids}
    if len(extra) != len(pids) or extra & previous:
        raise ValueError("Repeated previous identifiers")
    previous.update(extra)
    ids.extend(x[4:] for x in pids)
    prior.append({"path": path.relative_to(panel.base.ROOT).as_posix(), "sha256": SNAPSHOT, "rows": len(pids)})
    return previous, prior, ids, source


def collect(prior_root, out):
    if any((out / name).exists() for name in ("records.csv", "provenance.json")):
        raise FileExistsError("Refusing to replace an existing reserve")
    previous, prior, ids, source = references(prior_root)
    failures = []
    manifest = {
        "source": source["source"],
        "url": source["url"],
        "started_utc": panel.base.now(),
        "result_type": "lite",
        "panels": panel.PANELS,
        "years": [YEAR],
        "target_per_stratum": TAKE,
        "page_size": panel.base.PAGE_SIZE,
        "previous_samples": prior,
        "lookup": {
            "query": "SRC:MED AND EXT_ID:(PMIDs joined by OR)",
            "order": "Three previous CSVs in manifest order and file row order, batches numbered from 1",
            "batch_size": BATCH,
            "queries": [],
        },
        "sampling": (
            "Fixed 2025 reserve of 50 MED records for each of the six existing TITLE_ABS queries. "
            "Use the same first 500 results in default search order or all hits if fewer. "
            "Require matching MED identifier and publication year, nonempty journal, title words and publication "
            "types, and valid Y/N isOpenAccess, hasReferences and hasSuppl fields. Process panel A then B in "
            "listed order and sort within each query by ascending SHA-256 of decimal PMID. Before the quota, "
            "exclude any shared PMID, nonempty lowercased DOI or normalized title hash across all six previous "
            "samples and earlier reserve selections. Never rank by the flag values or replace a query. "
            "An incomplete quota prevents release of the entire reserve."
        ),
        "definitions": source["definitions"],
        "limitations": [
            "New article identities within the same queries, year and index. Journals and authors may overlap.",
            "Quota sampling, index ranking and removal of the earlier sample limit representativeness.",
            "Current DOI and title keys recovered for the previous CSVs may differ from their original values.",
            "Index flags at collection do not establish whether article material is absent.",
        ],
        "pages": [],
        "request_failures": failures,
    }
    strata = [(YEAR, p, field) for p, fields in panel.PANELS.items() for field in fields]
    batches = [ids[i:i + BATCH] for i in range(0, len(ids), BATCH)]
    out.mkdir(parents=True, exist_ok=True)
    seen, rows = set(), []
    try:
        with ThreadPoolExecutor(max_workers=3) as pool:
            for keys, info in pool.map(lambda b: panel.lookup(b, failures), enumerate(batches, 1)):
                previous.update(keys)
                manifest["lookup"]["queries"].append(info)
                if info["batch"] % 20 == 0 or info["batch"] == len(batches):
                    print("Deduplication batches verified", info["batch"], "/", len(batches), flush=True)
            for info, candidates in pool.map(lambda s: panel.page(s, failures), strata):
                kept, excluded = panel.select(candidates, info, previous, seen, take=TAKE)
                manifest["pages"].append({**info, "retained": len(kept), "exclusions": excluded})
                print(info["year"], info["field"], len(kept), flush=True)
                rows.extend(kept)
        if len(rows) != TAKE * len(strata) or len({r["id"] for r in rows}) != len(rows):
            raise ValueError("Incomplete or repeated reserve sample")
    except Exception as exc:
        manifest.update(error=type(exc).__name__, failed_utc=panel.base.now())
        panel.save(out / ("collection-failure-" + manifest["started_utc"].replace(":", "") + ".json"), manifest)
        raise

    raw = io.StringIO()
    writer = csv.DictWriter(raw, fieldnames=panel.COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    content = raw.getvalue().encode()
    manifest.update(sha256=panel.base.digest(content), rows=len(rows), snapshot_utc=panel.base.now())
    with (out / "records.csv").open("xb") as f:
        f.write(content)
    panel.save(out / "provenance.json", manifest)
    print(manifest["sha256"], len(rows))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--prior-root", type=Path, required=True)
    cli.add_argument("--out", type=Path, default=DEST)
    args = cli.parse_args()
    collect(args.prior_root, args.out)
