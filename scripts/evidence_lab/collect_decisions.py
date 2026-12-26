"""Freeze two panels of Europe PMC publication-index metadata with seven prior samples excluded."""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

if __package__:
    from . import collect_reserve as reserve
else:
    import collect_reserve as reserve

panel = reserve.panel
base = panel.base
DEST = base.ROOT / "docs/rsi/decision-study"
RESERVE_SHA = "b71a5aec7d9917e0c9e0bbd790b3128ed07146f04adc1f1dbdaaccf7301860bf"
PANELS = {
    "A": ["protein_content", "protein_concentration", "protein_levels"],
    "B": ["protein_kinase", "protein_degradation", "protein_family"],
}
YEARS = range(2011, 2026)
COLUMNS = [*panel.COLUMNS[:8], "pdf", "cited"]
PAGE = 250


def extend(previous, prior, ids, folder, sha, count):
    meta = json.loads((folder / "provenance.json").read_bytes())
    path = folder / "records.csv"
    data = path.read_bytes().replace(b"\r\n", b"\n")
    if meta["previous_samples"] != prior or sha != base.digest(data) or sha != meta["sha256"]:
        raise ValueError("Prior snapshot mismatch")
    pids = [r["id"] for r in csv.DictReader(io.StringIO(data.decode()))]
    if len(pids) != meta["rows"] or len(pids) != count or not all(re.fullmatch("MED/[1-9][0-9]*", p) for p in pids):
        raise ValueError("Prior identifier count or format mismatch")
    keys = {("pmid", p[4:]) for p in pids}
    if keys & previous or len(keys) != count:
        raise ValueError("Repeated prior identifiers")
    return (previous | keys, prior + [{"path": path.relative_to(base.ROOT).as_posix(), "rows": count, "sha256": sha}],
            ids + [p[4:] for p in pids])


def references(prior_root):
    previous, prior, ids, _ = reserve.references(prior_root)
    return extend(previous, prior, ids, reserve.DEST, RESERVE_SHA, 300)


def page(stratum, failures):
    year, group, field = stratum
    query = f'SRC:MED AND PUB_YEAR:{year} AND TITLE_ABS:"{field.replace("_", " ")}"'
    info, rows = panel.request(query, PAGE, f"{year}/{field}", failures)
    return {**info, "panel": group, "year": year, "field": field, "query": query}, rows


def select(items, info, previous, seen, take=base.TAKE):
    kept, excluded = [], Counter()
    for row in sorted(items, key=lambda r: base.digest(str(r.get("id")).encode())):
        parsed = base.parse(row, info["field"], info["year"])
        if not parsed:
            excluded["invalid_metadata"] += 1
            continue
        count = row.get("citedByCount")
        if row.get("hasPDF") not in ("Y", "N") or type(count) is not int or count < 0:
            excluded["missing_or_invalid_endpoint"] += 1
            continue
        keys, data = parsed
        if keys & previous:
            excluded["prior_corpus"] += 1
        elif keys & seen:
            excluded["duplicate"] += 1
        elif len(kept) == take:
            excluded["over_quota"] += 1
        else:
            seen.update(keys)
            kept.append({**{k: data[k] for k in COLUMNS[:7]}, "panel": info["panel"],
                         "pdf": int(row["hasPDF"] == "Y"), "cited": int(count >= 5)})
    return kept, dict(excluded)


def collect(prior_root, out, groups=PANELS, years=YEARS, exclude=references):
    if any((out / name).exists() for name in ("records.csv", "provenance.json")):
        raise FileExistsError("Refusing to replace a frozen snapshot")
    previous, prior, ids = exclude(prior_root)
    definitions = json.loads((panel.DEST / "provenance.json").read_bytes())["definitions"]
    failures = []
    meta = {
        "source": "Europe PMC", "url": base.API, "result_type": "lite", "started_utc": base.now(),
        "panels": groups, "years": list(years), "target_per_stratum": base.TAKE, "page_size": PAGE,
        "previous_samples": prior,
        "lookup": {
            "query": "SRC:MED AND EXT_ID:(PMIDs joined by OR)",
            "order": "Prior CSVs concatenated in manifest order then file row order. Batches numbered from 1.",
            "batch_size": reserve.BATCH, "queries": [],
        },
        "sampling": (
            "First page of 250 results or all hits if fewer, in default index order per TITLE_ABS phrase. "
            "Require matching MED identifier and year, nonempty journal, title words and publication types, "
            "valid Y/N isOpenAccess and hasPDF, and nonnegative integer citedByCount. Prioritize ascending year, "
            "then listed panel and field order, then increasing SHA-256 of decimal PMID. Exclude shared PMIDs, "
            "nonempty lowercased DOIs and normalized title hashes across every prior corpus and earlier selections. "
            "No ordering by index flags or citations. Require all quotas before release."
        ),
        "definitions": {
            **{k: definitions[k] for k in COLUMNS[:7]},
            "panel": "Prespecified query group",
            "pdf": "1 for Europe PMC lite hasPDF=Y and 0 for N at page retrieval",
            "cited": "1 for Europe PMC lite citedByCount >= 5 and 0 for counts 0 through 4 at page retrieval",
        },
        "limitations": [
            "A retrospective index snapshot. Citation counts depend on article age and can change after retrieval.",
            "The PDF flag describes index metadata. The search does not inspect full text or availability elsewhere.",
            "First-page sampling, quotas, deduplication and metadata completeness affect representativeness.",
            "Journals, authors, fields and years can overlap despite distinct article identities.",
            "Prior CSV titles and DOIs were rechecked using current MED metadata, which can change.",
        ],
        "pages": [], "request_failures": failures,
    }
    batches = [ids[i:i + reserve.BATCH] for i in range(0, len(ids), reserve.BATCH)]
    strata = [(y, p, f) for y in years for p, fields in groups.items() for f in fields]
    rows, seen = [], set()
    out.mkdir(parents=True, exist_ok=True)
    try:
        with ThreadPoolExecutor(max_workers=5) as pool:
            for keys, info in pool.map(lambda b: panel.lookup(b, failures), enumerate(batches, 1)):
                previous.update(keys)
                meta["lookup"]["queries"].append(info)
                if info["batch"] % 20 == 0 or info["batch"] == len(batches):
                    print("Verified prior batches", info["batch"], "/", len(batches), flush=True)
            for info, items in pool.map(lambda s: page(s, failures), strata):
                kept, excluded = select(items, info, previous, seen)
                meta["pages"].append({**info, "retained": len(kept), "exclusions": excluded})
                rows.extend(kept)
                print(info["year"], info["field"], len(kept), flush=True)
        if len(rows) != len(strata) * base.TAKE or len({r["id"] for r in rows}) != len(rows):
            raise ValueError("Incomplete or repeated sample")
    except Exception as exc:
        meta.update(error=type(exc).__name__, failed_utc=base.now())
        panel.save(out / ("collection-failure-" + meta["started_utc"].replace(":", "") + ".json"), meta)
        raise
    raw = io.StringIO()
    writer = csv.DictWriter(raw, fieldnames=COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    content = raw.getvalue().encode()
    meta.update(sha256=base.digest(content), rows=len(rows), snapshot_utc=base.now())
    with (out / "records.csv").open("xb") as f:
        f.write(content)
    panel.save(out / "provenance.json", meta)
    print(meta["sha256"], len(rows))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--prior-root", type=Path, required=True)
    cli.add_argument("--out", type=Path, default=DEST)
    args = cli.parse_args()
    collect(args.prior_root, args.out)
