"""Capture bibliographic metadata only. No abstracts, authors or article text."""

import hashlib
import json
import re
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlencode

TERMS = {"protein": "protein engineering", "imaging": "medical imaging", "rehab": "cardiac rehabilitation"}
# Non-technical rhetorical cues. The snapshot omits free text.
CUES = (
    "review reviews overview",
    "systematic meta metaanalysis",
    "update updates advances recent",
    "future perspectives prospects challenges opportunities directions",
    "current progress trends developments status emerging",
    "insights approaches strategies applications lessons role",
    "new novel improved development",
    "trial randomized randomised study cohort",
    "using via based through",
    "patients individuals participants data",
    "evaluation comparison analysis validation",
    "is are does can how what why",
)


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def extract(title):
    words = re.findall(r"[a-z]+", title.casefold())
    return [
        len(words),
        len(title),
        sum(c.isdigit() for c in title),
        sum(c.isupper() for c in title),
        title.count("-"),
        title.count(":"),
        int("?" in title),
        int("(" in title),
        int(title.startswith("[")),
        *[int(bool(set(words).intersection(c.split()))) for c in CUES],
    ]


def collect(dest):
    dest.mkdir(parents=True, exist_ok=True)
    for domain, term in TERMS.items():
        query = f'TITLE_ABS:"{term}" AND SRC:MED AND PUB_YEAR:[2000 TO 2024]'
        mark = "*"
        n = 0
        for i in range(100):
            file = dest / f"{domain}-{i:02}.json"
            if file.exists():
                page = json.loads(file.read_text())
                if page["query"] != query or page["mark"] != mark:
                    raise ValueError("Mismatched cursor")
            else:
                url = "https://www.ebi.ac.uk/europepmc/webservices/rest/search?" + urlencode(
                    {"query": query, "format": "json", "resultType": "lite", "pageSize": 1000, "cursorMark": mark}
                )
                raw = subprocess.check_output(["curl", "-fsSL", "--retry", "4", "--max-time", "90", url])
                packet = json.loads(raw)
                page = {
                    "query": query,
                    "mark": mark,
                    "next": packet.get("nextCursorMark"),
                    "count": packet["hitCount"],
                    "sha256": hashlib.sha256(raw).hexdigest(),
                    "records": [],
                }
                for r in packet["resultList"]["result"]:
                    title = (r.get("title") or "").strip()
                    journal = (r.get("journalTitle") or "").strip().casefold()
                    types = [t.strip().lower() for t in (r.get("pubType") or "").split(";") if t.strip()]
                    page["records"].append(
                        {
                            "domain": domain,
                            "pmid": r.get("pmid"),
                            "year": int(r.get("pubYear") or 0),
                            "journal": digest(journal)[:20] if journal else "",
                            "title_id": digest(re.sub(r"\W+", "", title.casefold())),
                            "doi": (r.get("doi") or "").strip().lower(),
                            "x": extract(title) if title else [],
                            "review": int("review" in types) if types else None,
                        }
                    )
                with file.open("x") as out:
                    json.dump(page, out, sort_keys=True)
                time.sleep(0.6)
            n += len(page["records"])
            print(domain, i, n, page["count"], flush=True)
            if n == page["count"]:
                break
            if not page["next"] or not page["records"] or page["next"] == mark:
                raise ValueError("Incomplete harvest")
            mark = page["next"]
        else:
            raise ValueError("Too many pages")


def freeze(dest, out):
    out.mkdir()
    pages = []
    pool = []
    for domain in TERMS:
        n = 0
        for file in sorted(dest.glob(domain + "-*.json")):
            page = json.loads(file.read_text())
            records = page.pop("records")
            n += len(records)
            pool.extend(records)
            pages.append(dict(file=file.name, size=len(records), **page))
        if not n or n != pages[-1]["count"]:
            raise ValueError("Incomplete domain")
    seen = set()
    kept = []
    excluded = []
    # Deterministic priority to earliest publication, then the protein corpus.
    for r in sorted(pool, key=lambda p: (p["year"], list(TERMS).index(p["domain"]), p["pmid"] or "")):
        keys = {(field, r[field]) for field in ("pmid", "doi", "title_id") if r[field]}
        if not (r["pmid"] and r["x"] and r["journal"] and 2000 <= r["year"] <= 2024 and r["review"] is not None):
            reason = "missing"
        elif keys & seen:
            reason = "duplicate"
        else:
            seen.update(keys)
            kept.append(r)
            continue
        excluded.append([r["domain"], r["pmid"], reason])
    with (out / "records.jsonl").open("xb") as f:
        for r in kept:
            f.write((json.dumps(r, sort_keys=True, separators=(",", ":")) + "\n").encode())
    (out / "provenance.json").write_text(json.dumps({"pages": pages, "excluded": excluded}, sort_keys=True))
    print(hashlib.sha256((out / "records.jsonl").read_bytes()).hexdigest())
    for domain in TERMS:
        group = [r for r in kept if r["domain"] == domain]
        fit = {p["journal"] for p in group if p["year"] <= 2009}
        test = {p["journal"] for p in group if p["year"] >= 2020}
        print(
            domain,
            len(group),
            len(test & fit),
            len(test - fit),
            [
                sum(a <= p["year"] <= b for p in group)
                for a, b in [(2000, 2009), (2010, 2011), (2012, 2019), (2020, 2024)]
            ],
        )


if __name__ == "__main__":
    collect(Path(sys.argv[1]))
    freeze(Path(sys.argv[1]), Path(sys.argv[2]))
