"""Audit unlabelled article eligibility, publication units and receipt coverage."""
from collections import Counter
from pathlib import Path
import json

from census import require, source, CACHE, YEARS, PLAN, start
from records import check_ids, digest, SIZE
import independent
import history


def choose(row, year, prior, freq):
    ids, names = prior
    id_count, title_count, doi_count = freq
    if row["id"] in ids:
        return "history_id"
    if id_count[row["id"]] > 1:
        return "other_year"
    if not row["title"] or not row["protein"]:
        return "title"
    if bytes.fromhex(row["title"]) in names:
        return "history_title"
    if title_count[row["title"]] > 1:
        return "repeated_title"
    if any(doi_count[d] > 1 for d in row["doi"]):
        return "repeated_doi"
    if not row["manual"]:
        return "indexing"
    if not year <= row["year"] <= year+2:
        return "completion"
    if not row["journal"]:
        return "journal"
    if len(row["topics"]) < 2 or not row["complete"]:
        return "headings"
    return "included"


def counts(records):
    pairs = [(y, r) for y in records for r in records[y]]
    return (Counter(r["id"] for y,r in pairs), Counter(r["title"] for y,r in pairs),
            Counter(k for y,r in pairs for k in r["doi"]))


def size_summary(c):
    return {str(n): dict(units=sum(m >= n for m in c.values()),
                         articles=sum(m for m in c.values() if m >= n),
                         blocks=sum(m//n for m in c.values()))
            for n in (1, 12, 16, 20, 24, 32, 40, 48, 64, 96)}


def protein_keys(row):
    return [h[0] for h in row["topics"] if h[-1]]


def spread(rows):
    journals = Counter(r["journal"] for r in rows)
    protein = [protein_keys(r) for r in rows]
    anchor = Counter(a[0] for a in protein if len(a) == 1)
    return dict(by_journal=size_summary(journals), by_single_protein_heading=size_summary(anchor),
                headings=len({h[0] for r in rows for h in r["topics"]}),
                assignments=sum(len(r["topics"]) for r in rows),
                protein_headings=len({t for group in protein for t in group}),
                with_any_protein_heading=sum(bool(a) for a in protein),
                with_one_protein_heading=sum(anchor.values()),
                without_doi=sum(not r["doi"] for r in rows))


def gather():
    start()
    prior = history.history()
    actual = history.fingerprint(*prior)
    require(actual == source.read(CACHE/"history.json"), "history mismatch")
    expected = independent.check(*prior, CACHE)
    events = [json.loads(line) for line in (CACHE/"metadata.jsonl").read_bytes().splitlines()]
    found = Counter(row["projected"] for row in events if "projected" in row)
    cert = {}
    articles = {}
    for y in YEARS:
        ids = check_ids(y)
        for m in range(13):
            require(found[digest((CACHE/f"{y}-{m:02d}.json").read_bytes())] == 1, "search receipt")
        manifest = CACHE/f"{y}-pages.json"
        cert[y] = digest(manifest.read_bytes())
        articles[y] = []
        pages = source.read(manifest)
        for name in sorted(pages):
            rc = source.read(CACHE/"receipts"/name)
            require(found[rc["projected"]] == 1, "metadata receipt")
            rows = source.read(CACHE/"inputs"/name)
            for i, row in enumerate(rows):
                row["index"] = [name, i]
                articles[y].append(row)
        require([r["id"] for r in articles[y]] == ids, "page coverage")
    require(sum(found.values()) == sum(13+(len(rows)+SIZE-1)//SIZE for rows in articles.values()),
            "additional receipts")
    freq = counts(articles)
    eligible, reports = {}, {}
    for y, rows in articles.items():
        flow = Counter(choose(r, y, prior, freq) for r in rows)
        keep = [r for r in rows if choose(r, y, prior, freq) == "included"]
        require({r["id"] for r in keep} == expected[y], "separate eligibility calculation")
        eligible[y] = keep
        reports[y] = dict(flow=flow, eligible=digest(source.encoded(keep)),
                          raw=len(rows), **spread(keep))
    overlap = {}
    for name, fn in [("journals", lambda r: [r["journal"]]),
                     ("headings", lambda r: [h[0] for h in r["topics"]]),
                     ("protein_headings", protein_keys)]:
        a,b = ({x for r in eligible[y] for x in fn(r)} for y in YEARS)
        overlap[name] = len(a & b)
    report = dict(plan=PLAN, prior=actual, years=reports, overlap=overlap, manifests=cert,
                  successes=sum(found.values()), failed=len(events)-sum(found.values()),
                  metadata=digest((CACHE/"metadata.jsonl").read_bytes()))
    return report, eligible


if __name__ == "__main__":
    report, keep = gather()
    for y, rows in keep.items():
        source.save(CACHE/f"{y}-eligible.json",source.encoded(rows))
    source.save(CACHE/"inventory.json",source.encoded(report))
    print(json.dumps(report, indent=2))
