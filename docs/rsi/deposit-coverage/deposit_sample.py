"""Independent journal sample for a frozen transfer. No link field is used here."""
from collections import Counter
import sys
from types import SimpleNamespace

import deposit_collect as intake
import deposit_records as rules
import deposit_service as service
import verify_deposit_records as check
from deposit_service import HERE, STUDY, document, home, need, pack, put, read, sha
import access_admission as earlier
import deposit_history as source
import access_records as med
from verify_journals import _parts, _serials

HISTORICAL = "02cce48633dec9788e9989c99da71736243eeab20d50970cd4a51277a91fd313"
SAMPLE = HERE / "sample.json"
ORIGINAL = HERE / "allocation.lock"
LOCK = HERE / "allocation_readers.lock"
FILES = ("deposit_sample.py", "deposit_records.py", "verify_deposit_records.py", "test_deposit_records.py",
         "deposit_history.py", "test_deposit_history.py", "READERS.md")
DEPENDENCIES = ("access_admission.py", "availability.py", "access_records.py", "verify_journals.py",
                "pages.py", "access_opportunities.py")


def setup(key):
    report = document(intake.REPORT, key)
    intake.verify_data(report, report["plan"])
    protocol = document(earlier.LOCK, document(earlier.REPORT, HISTORICAL)["plan"])
    need(read(earlier.LOCK) == earlier.protocol(protocol["collection"]))
    frozen = "9192b37d2513c0d8facf36189f04423c767fcbe6cf8e3e99dd2142df9b823c83"
    old = document(ORIGINAL, frozen)
    files = {k: sha(read(HERE/k)) for k in FILES}
    prior = {k: sha(read(STUDY/k)) for k in DEPENDENCIES}
    need(old["collected"] == key and old["previous"] == HISTORICAL and old["previous_code"] == prior)
    need({k for k, digest in old["local"].items() if files[k] != digest} == {"deposit_sample.py"})
    return pack(dict(collected=key, previous=HISTORICAL, local=files, previous_code=prior, original=frozen))


def med_entry(row, clean, tags):
    title = med.field(row, "title")
    _, aliases, _ = med.with_aliases(row, clean(title), tags)
    journal = med.field(row, "journalTitle")
    serials = med.field(row, "journalIssn")
    codes = med.identifiers(serials)
    need(codes == _serials(serials) and med.words(journal) == _parts(journal))
    if med.words(journal):
        codes.add("j"+" ".join(med.words(journal)))
    return SimpleNamespace(keys=aliases, venues=frozenset(codes))


def med_inventory(reader):
    panels, report = source.eligibility(HISTORICAL)
    clean = source.text_fields.clean
    study_roles = {"fit", "wave1", "wave2", "wave3", "wave4", "fit_text"}
    locations = {v: (r, g["group"]) for r, groups in panels.items() for g in groups for v in g["works"]}
    need(len(locations) == 3216 and sum(len(panels[k]) for k in study_roles) == 187)
    rows, reserved, bylines, assigned = [], set(), set(), Counter()
    for _, data in earlier.pages.read_pages(report):
        work = med_entry(data, clean, reader.tags)
        rows.append(work)
        identity = source.order("entry", data["id"])
        if identity in locations:
            role, label = locations[identity]
            assigned[label] += 1
            need(work.venues)
            reserved.update(work.venues)
            if role in study_roles:
                bylines.update(med.bylines(med.field(data, "authorString")))
    need(len(rows) == 77209 and len(assigned) == 402 and set(assigned.values()) == {8})
    records = earlier.pages.check_probes(document(earlier.a.OUTPUT, earlier.pages.PRIOR))
    probes = [med_entry(v, clean, reader.tags) for v in records]
    return rows, probes, reserved, bylines


def observed(report, reader):
    initial = document(intake.PLAN, report["plan"])
    seeds = document(service.REPORT, initial["probe"])
    probes = service.collect(seeds["plan"], False)
    cleaner = source.text_fields.clean
    reserved = set()
    for item, span in zip(probes, service.PROBE, strict=True):
        row = rules.projection(item, span, cleaner, reader.tags)
        check.inspect(row, span, item, cleaner, reader.tags)
        reserved.update(row.keys)
    rows = []
    for span, record in intake.replay(report):
        item = rules.projection(record, span, cleaner, reader.tags)
        check.inspect(item, span, record, cleaner, reader.tags)
        rows.append(item)
    repeated = Counter(v.number for v in rows)
    need(len(rows) == report["returned"] and len(repeated) == report["distinct"])
    need(sum(n for n in repeated.values() if n > 1) == report["repeated"])
    return rows, reserved


def compare(rows, history, archive, used, bylines):
    primary, marks, flow = rules.label(rows, history, archive, used)
    secondary = check.recount(rows, archive, used, history, marks, flow)
    need(primary == secondary, "journal assignment")
    sample, summary = rules.assignment(primary, bylines)
    check.confirm(secondary, bylines, sample, summary)
    return pack(sample), dict(flow=flow, results=summary, labels=sha(pack(marks)))


def calculate(key):
    plan = document(LOCK, key)
    need(read(LOCK) == setup(plan["collected"]))
    sys.path.insert(0, str(earlier.PREPRINT))
    import intake as past
    need(past.HERE == earlier.PREPRINT)
    prior, stage, reader, originals = past.prepare()
    deposits, size = past.project(past.v.source(), reader.tags)
    need(size == document(earlier.PREPRINT/"intake.json", earlier.PREPRINT_REPORT)["source"])
    archive, probes, assigned, names = med_inventory(reader)
    print("archived citations", len(originals), len(deposits), len(archive), flush=True)
    rows, seeds = observed(document(intake.REPORT, plan["collected"]), reader)
    print("articles projected", len(rows), flush=True)
    match, records = earlier.historical(rows, originals, prior, stage, reader, deposits, probes)
    need(len(match) == 17 and match.keys().isdisjoint({"probes", "med_articles"}))
    match.update(probes=seeds, med_articles={key for item in archive for key in item.keys})
    data, checks = compare(rows, match, archive, assigned, names)
    return data, dict(protocol=key, older=records, **checks)


def run(args):
    need(len(args) == 2 and args[0] in ("--plan", "--record", "--check"))
    dest = home() / "placement.json"
    if args[0] != "--check":
        need(not dest.exists() and not SAMPLE.exists())
    if args[0] == "--plan":
        print("plan", put(LOCK, setup(args[1])))
        return
    create = args[0] == "--record"
    private, report = calculate(args[1])
    report["assignment"] = put(dest, private, create)
    print("first", report["flow"]["first"])
    print("groups", report["results"])
    print("sample", put(SAMPLE, pack(report), create))


if __name__ == "__main__":
    run(sys.argv[1:])
