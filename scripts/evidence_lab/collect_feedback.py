"""Collect de-duplicated, public Europe PMC lite bibliometrics for the two feedback panels."""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlencode

if __package__:
    from . import collect as base
    from . import collect_external as external
else:
    import collect as base
    import collect_external as external

DEST = base.ROOT / "docs/rsi/feedback-study"
PANELS = {
    "A": ["protein_aggregation", "protein_binding", "protein_conformation"],
    "B": ["protein_expression", "protein_localization", "protein_phosphorylation"],
}
YEARS = range(2015, 2026)
COLUMNS = [*base.COLUMNS[:7], "panel", "references", "supplement"]


def previous_samples(prior_root):
    keys, prior = base.exclusions(prior_root)
    identifiers = []
    waves = []
    for folder in (base.DATA, external.DEST):
        manifest = json.loads((folder / "provenance.json").read_bytes())
        path = folder / "records.csv"
        raw = path.read_bytes().replace(b"\r\n", b"\n")
        if base.digest(raw) != manifest["sha256"] or prior != manifest["previous_samples"]:
            raise ValueError("Prior corpus checksum mismatch")
        ids = [r["id"] for r in csv.DictReader(io.StringIO(raw.decode()))]
        if len(ids) != manifest["rows"] or not all(re.fullmatch("MED/[1-9][0-9]*", i) for i in ids):
            raise ValueError("Invalid prior corpus identifiers")
        identifiers.extend(i[4:] for i in ids)
        waves.append({"path": path.relative_to(base.ROOT).as_posix(), "rows": len(ids), "sha256": manifest["sha256"]})
    if len(set(identifiers)) != len(identifiers) or any(("pmid", i) in keys for i in identifiers):
        raise ValueError("Repeated prior corpus identifier")
    keys.update(("pmid", i) for i in identifiers)
    return keys, prior + waves, identifiers


def request(query, size, label, failures):
    url = base.API + "?" + urlencode({"query": query, "format": "json", "resultType": "lite", "pageSize": size})
    retry_log = []
    try:
        response, sha = base.fetch(url, retry_log)
        candidates = response["resultList"]["result"]
        info = {"utc": base.now(), "response_sha256": sha, "hits": response["hitCount"], "received": len(candidates)}
        return info, candidates
    finally:
        # Keep the public query labels; no raw titles, DOIs, article content or request bodies.
        failures.extend(dict(label=label, **{k: v for k, v in r.items() if k != "url"}) for r in retry_log)
        time.sleep(0.8)


def lookup(batch, failures):
    number, ids = batch
    query = "SRC:MED AND EXT_ID:(" + " OR ".join(ids) + ")"
    info, rows = request(query, len(ids), f"lookup/{number}", failures)
    if len(rows) != len(ids) or {r["id"] for r in rows} != set(ids):
        raise ValueError(f"Incomplete prior PMID batch {number}")
    keys = set()
    for row in rows:
        if row["source"] != "MED" or row["id"] != row["pmid"] or not row.get("title"):
            raise ValueError(f"Unusable prior PMID batch {number}")
        normal = re.sub(r"\W+", "", row["title"].strip().casefold())
        keys.update(base.keyset(row["id"], row.get("doi"), base.digest(normal.encode())))
    return keys, {"batch": number, **info}


def page(stratum, failures):
    year, panel, field = stratum
    phrase = field.replace("_", " ")
    query = f'SRC:MED AND PUB_YEAR:{year} AND TITLE_ABS:"{phrase}"'
    info, candidates = request(query, base.PAGE_SIZE, f"{year}/{field}", failures)
    return {**info, "panel": panel, "field": field, "year": year, "query": query}, candidates


def select(items, info, previous, seen, take=base.TAKE):
    kept = []
    excluded = Counter()
    for row in sorted(items, key=lambda r: base.digest(str(r.get("id")).encode())):
        parsed = base.parse(row, info["field"], info["year"])
        if not parsed:
            excluded["invalid_metadata"] += 1
            continue
        if any(row.get(k) not in ("Y", "N") for k in ("hasReferences", "hasSuppl")):
            excluded["missing_or_invalid_flag"] += 1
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
                         "references": int(row["hasReferences"] == "Y"),
                         "supplement": int(row["hasSuppl"] == "Y")})
    return kept, dict(excluded)


def save(path, data):
    with path.open("x", encoding="utf8", newline="\n") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")


def collect(prior_root, out):
    if any((out / name).exists() for name in ("records.csv", "provenance.json")):
        raise FileExistsError("Use a fresh snapshot directory")
    previous, prior, ids = previous_samples(prior_root)
    definitions = json.loads((base.DATA / "provenance.json").read_bytes())["definitions"]
    meta = {
        "source": "Europe PMC",
        "url": base.API,
        "started_utc": base.now(),
        "result_type": "lite",
        "panels": PANELS,
        "years": list(YEARS),
        "target_per_stratum": base.TAKE,
        "page_size": base.PAGE_SIZE,
        "previous_samples": prior,
        "lookup": {
            "query": "SRC:MED AND EXT_ID:(PMIDs joined by OR)",
            "order": "Concatenate the two prior CSVs in manifest order, retaining their row order. Batches start at 1.",
            "batch_size": external.BATCH,
            "queries": [],
        },
        "sampling": (
            "First page in default index order per query. Require matching MED PMID and publication year, "
            "nonempty title words, journal and publication types, and valid Y/N isOpenAccess, hasReferences "
            "and hasSuppl flags. Select by ascending SHA-256 of decimal PMID, without ranking by outcomes. "
            "Within ascending year, process A then B in listed field order. Exclude shared PMIDs, nonempty "
            "lowercased DOIs and normalized title hashes against the five prior corpora and retained records."
        ),
        "definitions": {
            **{k: definitions[k] for k in COLUMNS[:7]},
            "panel": "Query group A or B fixed after checking availability and before outcome analysis",
            "references": "1 if Europe PMC lite hasReferences=Y and 0 if N at collection",
            "supplement": "1 if Europe PMC lite hasSuppl=Y and 0 if N at collection",
        },
        "limitations": [
            "In 2025 no eligible records remained for protein folding, structure, stability or interactions. "
            "Replacement queries were applied to all years after coverage checks. See collection-coverage-*.json.",
            "These flags record the state of indexing at collection. An N flag does not establish absence in an article.",
            "Title and abstract searches can overlap. First-page ranking, quotas, deduplication and metadata availability affect selection.",
            "Unique MED records can share journals, years, authors and subjects. Panels may therefore be correlated.",
            "The two prior CSVs' DOI and title keys were recovered by PMID at collection and can change over time.",
        ],
        "pages": [],
        "request_failures": [],
    }
    seen, rows = set(), []
    failures = meta["request_failures"]
    batches = [ids[i:i + external.BATCH] for i in range(0, len(ids), external.BATCH)]
    strata = [(y, p, f) for y in YEARS for p, fields in PANELS.items() for f in fields]
    out.mkdir(parents=True, exist_ok=True)
    try:
        with ThreadPoolExecutor(max_workers=3) as pool:
            for keys, info in pool.map(lambda b: lookup(b, failures), enumerate(batches, 1)):
                previous.update(keys)
                meta["lookup"]["queries"].append(info)
            print("Verified prior PMID lookups", len(ids), flush=True)
            for info, candidates in pool.map(lambda s: page(s, failures), strata):
                kept, excluded = select(candidates, info, previous, seen)
                meta["pages"].append({**info, "retained": len(kept), "exclusions": excluded})
                print(info["year"], info["field"], len(kept), flush=True)
                if len(kept) != base.TAKE:
                    raise ValueError("Incomplete quota")
                rows.extend(kept)
    except Exception as exc:
        meta.update(error=type(exc).__name__, failed_utc=base.now())
        save(out / ("collection-failure-" + meta["started_utc"].replace(":", "") + ".json"), meta)
        raise

    raw = io.StringIO()
    writer = csv.DictWriter(raw, fieldnames=COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    content = raw.getvalue().encode()
    meta.update(sha256=base.digest(content), rows=len(rows), snapshot_utc=base.now())
    with (out / "records.csv").open("xb") as f:
        f.write(content)
    save(out / "provenance.json", meta)
    print(meta["sha256"], len(rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prior-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=DEST)
    args = parser.parse_args()
    collect(args.prior_root, args.out)
