"""Offline historical matching, assignment and replay from the preserved Lite replies."""
import re
import sys

import availability as a
from availability import HERE, document, home, http, need, pack, put, read, sha
import pages
import access_records as screen
import verify_journals as other

PREPRINT = HERE.parent / "citation-refresh"
PREPRINT_REPORT = "925c9e115911978e977eb470cb828d4d8f37908303bedeec1da6c3cf99dd08a7"
EARLIER = {
    "article_numbers.py": "bafff90ab19c5b9be204cf71160ec4d984fa4771eb7f87a5575cccfbfa7f57c6",
    "calendar_days.py": "d0ce09f1139f6f83347a0c2263cf0fa1f5f9da28fde136427c95804066f032d5",
    "enumeration.json": "f64040b3c6fcecb16d98b54c1c9d18e94f4ea47d0c1164c1fa85a2c0b396f01f",
    "metadata_fields.py": "a2d8f5d096de7f39961e2bb47f510231edcb6d678dbd98225bb9906b6f7f706f",
    "text_fields.py": "1e40de18190257fb67392f9f999d9fa2188254507fe12723ee2b9a8ee37d928a",
    "fetch_metadata.py": "28133fca6bc99e9e0a34db5404215e03f1bfb477f9a57a86a37e0401b0dc08e9",
    "screen_records.py": "9f1d1b26a5f8537ea8652f7a40f3eaba6853235a77c7b32ed97a2d164fdf546a"
}
FILES = ("ENROLLMENT.md", "access_admission.py", "access_records.py", "verify_journals.py", "test_journals.py")
LOCK = HERE / "inventory.lock"
REPORT = HERE / "inventory.json"


def protocol(key):
    batch = document(pages.RESULT, key)
    need(read(pages.LOCK, batch["spec"]) == pages.plan())
    prior = document(PREPRINT / "intake.json", PREPRINT_REPORT)
    spec = document(PREPRINT / "intake_names.lock", prior["plan"])
    for name, pin in spec["code"].items():
        read(PREPRINT / name, pin)
    for name, pin in {**spec["previous_code"], **EARLIER}.items():
        read(a.PREVIOUS / name, pin)
    return pack(dict(collection=key, earlier=EARLIER, preprints=PREPRINT_REPORT,
                     files={k: sha(read(HERE/k)) for k in FILES}))


def calendar(prev, reader):
    """Full MED listing, including articles that never entered the previous capped sample."""
    acquisition, schema = prev.source.days, prev.source.schema
    report = document(acquisition.PUBLIC, EARLIER["enumeration.json"])
    raw, trace, counts = set(), [], []
    for i, day in enumerate(acquisition.dates()):
        ids = schema.list_day(i, day, acquisition.home() / "dates", False, trace)
        counts.append([day, len(ids), sha(pack(ids))])
        raw.update(ids)
    http.verify_log(acquisition.home() / "dates", trace)
    need(pack(trace) == pack(report["trace"]) and counts == report["coverage"])
    need(len(raw) == report["available"] == 78740)
    return set(reader.tags("", (), sorted(raw)))


def historical(rows, past, prev, stage, reader, prior, probes):
    old = prev.old()
    names = prev.screen.SOURCE
    need(len(names) == 5 and set(names.values()) == set(old)-{"venues", "people"})
    index = {k: set(old[v]) for k, v in names.items()}
    index["previous_intake"] = {v for r in past for v in r["keys"]}
    index["calendar"] = calendar(prev, reader)
    index["probe"] = set().union(*(r.keys for r in probes))
    index["preprints"] = {v for r in prior for v in r["keys"]}
    need(all(index.values()))
    # w is a local fallback for verbatim DOI duplicates. The historical
    # reader accepts only its own five types, including normalized DOIs.
    lookup = [dict(keys=[v for v in r.keys if not v.startswith("w")],
                   numbers=r.numbers) for r in rows]
    lookup.extend(dict(keys=r["keys"], numbers=r["numbers"]) for r in past)
    archive, details = prev.history.previous.prior.historical.history(lookup, stage, reader)
    need(set(archive) == set(prev.screen.HISTORY) and set(index).isdisjoint(archive))
    expected = document(PREPRINT / "intake.json", PREPRINT_REPORT)["prior"]
    need(pack(details) == pack(expected), "historical reader coverage")
    index.update(archive)
    need(len(index) == 17 and all(isinstance(t, set) for t in index.values()))
    return index, details


def observations(report, prev, reader):
    rows = []
    clean = prev.fields.text.clean
    for span, item in pages.read_pages(report):
        row = screen.project(item, span, clean, reader.tags)
        other.compare(row, span, item, clean, reader.tags)
        rows.append(row)
    need(len(rows) == report["rows"] and len({r.number for r in rows}) == report["distinct"])
    probes = pages.check_probes(document(a.OUTPUT, pages.PRIOR))
    excluded = [screen.project(x, (f"{year}-01-01", f"{year}-12-31"), clean, reader.tags)
                for x, year in zip(probes, a.YEARS, strict=True)]
    return rows, excluded


def allocate(rows, index, report):
    groups, labels, flow = screen.classify(rows, index)
    replica = other.recount(rows, index, labels, flow)
    need(groups == replica, "journal grouping")
    reserved, remaining = screen.separate(groups)
    need((reserved, remaining) == other.split(replica), "allocation before flags")
    allowed = {r.number for k in remaining for r in groups[k]}
    withheld = {r.number for k in reserved for r in groups[k]}
    need(allowed.isdisjoint(withheld))
    full, count = set(), 0
    for _, item in pages.read_pages(report):
        if item["id"] in allowed:
            count += 1
            if item["inEPMC"] == "Y":
                full.add(item["id"])
    need(count == len(allowed) and full.isdisjoint(withheld))
    roster, status = screen.assign(groups, reserved, remaining, full)
    assignment, shares = screen.export(roster)
    other.reconstruct(replica, full, assignment, status, shares)
    need(flow["first"]["eligible"] == status["eligible_articles"])
    return assignment, dict(flow=flow, sample=status, overlap=shares, decisions=sha(pack(labels)))


def evaluate(pin):
    request = document(LOCK, pin)
    key = request["collection"]
    need(read(LOCK) == protocol(key))
    report = document(pages.RESULT, key)
    sys.path.insert(0, str(PREPRINT))
    import intake as earlier
    need(earlier.HERE == PREPRINT)
    prev, stage, reader, records = earlier.prepare()
    past, dims = earlier.project(earlier.v.source(), reader.tags)
    need(dims == document(PREPRINT / "intake.json", PREPRINT_REPORT)["source"])
    print("earlier coverage", len(records), len(past), flush=True)
    rows, excluded = observations(report, prev, reader)
    print("citations checked", len(rows), flush=True)
    index, references = historical(rows, records, prev, stage, reader, past, excluded)
    print("historical sources", len(index), flush=True)
    table, summary = allocate(rows, index, report)
    return pack(table), dict(plan=pin, scanned=references, **summary)


def run(args):
    need(len(args) == 2 and args[0] in ("--plan", "--record", "--check"))
    need(re.fullmatch("[a-f0-9]{64}", args[1]))
    dest = home() / "panels.json"
    if args[0] != "--check":
        need(not REPORT.exists() and not dest.exists())
    if args[0] == "--plan":
        print("locked", put(LOCK, protocol(args[1])))
        return
    write = args[0] == "--record"
    content, summary = evaluate(args[1])
    summary["assignment"] = put(dest, content, write)
    print("flow", summary["flow"]["first"])
    print("sample", summary["sample"])
    print("report", put(REPORT, pack(summary), write))


if __name__ == "__main__":
    run(sys.argv[1:])
