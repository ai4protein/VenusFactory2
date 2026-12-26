"""Freeze a small, de-duplicated sample of Europe PMC MED metadata.

Run explicitly from a checkout. The application reads only the frozen CSV.
Only the public lite metadata endpoint is contacted. Raw records stay in memory.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

API = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
FIELDS = {
    "protein_structure": "structural biology",
    "proteomics": "proteomics",
    "bioinformatics": "bioinformatics",
}
YEARS = range(2017, 2026)
TAKE = 100
PAGE_SIZE = 500
COLUMNS = "id,year,field,journal,words,question,colon,review,open_access".split(",")
PRIOR = (
    "scientist-review-v4/dataset/records.jsonl",
    "scientist-protein-evidence-v5/input/records.jsonl",
    "scientist-codex-pilot/input/records.jsonl",
)
ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "src/agent/scientist/evidence_lab/data"


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def keyset(pmid: str, doi: str, title_id: str) -> set[tuple[str, str]]:
    values = {"pmid": str(pmid or "").strip(), "doi": (doi or "").strip().lower(), "title_id": title_id}
    return {(key, value) for key, value in values.items() if value}


def exclusions(root: Path):
    seen = set()
    prior = []
    for path in PRIOR:
        content = (root / path).read_bytes()
        lines = content.splitlines()
        if not lines:
            raise ValueError(f"Empty exclusion file {path}")
        for line in lines:
            row = json.loads(line)
            seen.update(keyset(row["pmid"], row["doi"], row["title_id"]))
        prior.append({"path": path, "sha256": digest(content), "rows": len(lines)})
    return seen, prior


def parse(row: dict, field: str, year: int):
    pmid = str(row.get("id") or "")
    if row.get("source") != "MED" or not re.fullmatch(r"[1-9][0-9]{0,11}", pmid):
        return None
    if str(row.get("pmid") or "") != pmid or str(row.get("pubYear")) != str(year):
        return None
    title = (row.get("title") or "").strip()
    journal = " ".join((row.get("journalTitle") or "").split()).casefold()
    types = {v.strip().casefold() for v in (row.get("pubType") or "").split(";") if v.strip()}
    access = row.get("isOpenAccess")
    words = len(re.findall(r"[^\W_]+", title))
    if not journal or not words or not types or access not in ("Y", "N"):
        return None
    title_id = digest(re.sub(r"\W+", "", title.casefold()).encode())
    keys = keyset(pmid, row.get("doi"), title_id)
    return keys, {
        "id": f"MED/{pmid}",
        "year": year,
        "field": field,
        "journal": digest(journal.encode())[:20],
        "words": words,
        "question": int("?" in title),
        "colon": int(":" in title),
        "review": int("review" in types),
        "open_access": int(access == "Y"),
    }


def select(records, field, year, previous, seen, take=TAKE):
    """Order by ID only. Never rank, stratify or select on the outcomes."""
    selected = []
    rejected = Counter()
    ordered = sorted(records, key=lambda item: digest(str(item.get("id")).encode()))
    for item in ordered:
        parsed = parse(item, field, year)
        if parsed is None:
            rejected["invalid_or_missing"] += 1
            continue
        keys, data = parsed
        if keys & previous:
            rejected["prior_corpus"] += 1
        elif keys & seen:
            rejected["duplicate"] += 1
        elif len(selected) == take:
            rejected["over_quota"] += 1
        else:
            seen.update(keys)
            selected.append(data)
    if len(selected) != take:
        raise ValueError(f"Insufficient eligible records for {field}/{year}: {len(selected)} of {take}")
    return selected, dict(rejected)


def fetch(url, log):
    for attempt in range(1, 4):
        try:
            request = Request(url, headers={"User-Agent": "VenusFactory2/metadata-snapshot-1"})
            with urlopen(request, timeout=20) as response:
                raw = response.read(5_000_001)
            if len(raw) > 5_000_000:
                raise ValueError("Oversized response")
            return json.loads(raw), digest(raw)
        except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as exc:
            code = getattr(exc, "code", None)
            log.append(dict(url=url, attempt=attempt, error=type(exc).__name__, http=code, at=now()))
            if attempt == 3 or (code and code < 500 and code not in (408, 429)):
                raise
            time.sleep(2**attempt)


def page(stratum):
    year, field = stratum
    query = f'SRC:MED AND PUB_YEAR:{year} AND TITLE_ABS:"{FIELDS[field]}"'
    url = API + "?" + urlencode({"query": query, "format": "json", "resultType": "lite", "pageSize": PAGE_SIZE})
    log = []
    response, sha = fetch(url, log)
    candidates = response["resultList"]["result"]
    detail = {
        "query": query, "url": url, "year": year, "field": field, "utc": now(),
        "response_sha256": sha, "hits": response["hitCount"], "received": len(candidates),
    }
    time.sleep(0.8)
    return detail, candidates, log


def collect(prior_root, out):
    if out.exists() and any(out.iterdir()):
        raise FileExistsError("Use a new output directory for a new snapshot")
    previous, prior = exclusions(prior_root)
    meta = {
        "source": "Europe PMC",
        "url": API,
        "started_utc": now(),
        "fields": FIELDS,
        "years": list(YEARS),
        "target_per_stratum": TAKE,
        "previous_samples": prior,
        "sampling": (
            "First lite search page per query in default Europe PMC order. "
            "Select by increasing SHA-256 of decimal PMID within each page. "
            "Prioritise earlier publication years and then protein_structure, proteomics, bioinformatics. "
            "Exclude shared PMIDs, nonempty lowercased DOIs and normalised title hashes "
            "across the three prior corpora and previously selected rows."
        ),
        "definitions": {
            "id": "MED/PMID. Resolve at https://europepmc.org/article/MED/{PMID}",
            "journal": "First 20 SHA-256 hex digits of whitespace-normalised casefolded journalTitle",
            "words": "Number of runs of Unicode letters or digits in the indexed title",
            "question": "Presence of ASCII question mark in the title",
            "colon": "Presence of ASCII colon in the title",
            "review": "Exact token review in semicolon-separated casefolded pubType",
            "open_access": "Europe PMC isOpenAccess=Y at collection",
            "year": "Europe PMC pubYear",
            "field": "Membership in a title or abstract phrase search, assigned before analysis",
        },
        "limitations": [
            "Retrospective metadata sample. Indexing, review labels and open-access status may change over time.",
            "Fixed quotas, first-page ranking, missing metadata and deduplication affect representativeness.",
            "The same journal can appear in several years and fields. Search topics can overlap.",
            "Metadata indicators describe publishing and indexing. They do not measure experimental efficacy.",
        ],
        "pages": [],
        "request_failures": [],
    }
    seen = set()
    rows = []
    strata = [(year, field) for year in YEARS for field in FIELDS]
    # The commit order, and thus the cross-field de-duplication, is independent of network timing.
    with ThreadPoolExecutor(max_workers=3) as workers:
        for detail, candidates, log in workers.map(page, strata):
            field, year = detail["field"], detail["year"]
            meta["request_failures"].extend(log)
            kept, excluded = select(candidates, field, year, previous, seen)
            rows.extend(kept)
            meta["pages"].append({**detail, "retained": len(kept), "exclusions": excluded})
            print(year, field, len(kept), flush=True)
    raw = io.StringIO()
    writer = csv.DictWriter(raw, fieldnames=COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    content = raw.getvalue().encode()
    meta.update(sha256=digest(content), rows=len(rows), snapshot_utc=now())
    out.mkdir(parents=True, exist_ok=True)
    with (out / "records.csv").open("xb") as f:
        f.write(content)
    with (out / "provenance.json").open("x", encoding="utf-8", newline="\n") as f:
        json.dump(meta, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(meta["sha256"], len(rows))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--prior-root", type=Path, required=True, help="Directory holding the three reference cohorts")
    cli.add_argument("--out", type=Path, default=DATA)
    args = cli.parse_args()
    collect(args.prior_root, args.out)
