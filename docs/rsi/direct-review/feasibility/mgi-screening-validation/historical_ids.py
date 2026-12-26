"""Rebuild the cumulative PMID exclusion. Never rank anything, decode old labels or load outcomes."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
FOLDER = HERE.parent
sys.path.insert(0, str(FOLDER/"venus-research"))
from scripts.evidence_lab import direct_panels as d


def need(ok):
    if not ok:
        raise ValueError("Unverified historical inventory")


def audit_ids():
    source = FOLDER / "expert-validation"
    original = d.passage._json(source/"exclusions.json")
    ids = set(original["ids"])
    need(len(ids)==len(original["ids"]) and all(map(d.mesh._pmid,ids)))
    need(d._digest(original)==d.passage.HISTORY["exclusions"])
    del original
    stages = {"history_pre2008":len(ids)}
    index = d.passage._json(source/"identifiers.json")
    need(d._digest(index)==d.passage.HISTORY["identifiers"])
    ids.update(index)
    need(d._digest(sorted(ids))==d.passage.HISTORY["union"])
    stages["after_full_2008"] = len(ids)
    for name,_ in d.passage.SOURCES.values():
        raw = d._read(FOLDER/"passage-validation"/name, d.passage.HASHES[name])
        ids.update(p for _,p,_ in d.passage._lines(raw))
    stages["after_full_passage"] = len(ids)
    root = FOLDER/"review-inheritance-validation"
    raw = d._read(root/d.review_archive.FILENAME, d.review_archive.SHA256)
    greek = {row.partition(b"\t")[0].decode("ascii") for row in raw.splitlines()}
    need(len(greek)==d.review_archive.RECORDS and all(map(d.mesh._pmid,greek)))
    ids.update(greek)
    stages["after_full_greek"] = len(ids)
    index = d.passage._json(root/"index09"/"identifiers.json")
    need(len(index)==len(set(index))==25103 and all(map(d.mesh._pmid,index)))
    ids.update(index)
    stages["after_full_2009"] = len(ids)
    years = {}
    for year in ("2023","2022"):
        cache = FOLDER / d.YEARS[year][0]
        rules, _, files, events, receipts = d._receipts(year, cache)
        need(len(ids)==rules["history"]["ids"])
        need(d._digest(sorted(ids))==rules["history"]["ids_sha256"])
        reader = d._Pages(cache, rules, receipts)
        docs = reader.collect()
        selected = d._json(files["cohort.json"])["selected"]
        need(len(selected)==len(set(selected))==600 and set(selected)<={r["id"] for r in docs})
        refs = {pid:reader.collect(pid) for pid in selected}
        reader.finish()
        meta = d._json(files["inventory.json"])
        need(d._digest(meta)==events[-1]["inventory_sha256"])
        need(d._digest([docs,refs])==meta["source_sha256"])
        new = set()
        for group in [docs,*refs.values()]:
            for r in group:
                pid = r["id"].strip()
                if r["source"]=="MED" and pid.isascii() and pid.isdecimal() and int(pid):
                    new.add(str(int(pid)))
        years[year] = dict(search=len(docs), bibliographies=len(refs),
                           references=sum(map(len,refs.values())), ids=len(new),
                           ids_sha256=d._digest(sorted(new)), earlier=len(ids & new))
        ids.update(new)
        stages["after_full_"+year] = len(ids)
    summary = dict(stages=stages, acquisitions=years, unique=len(ids),
                   ids_sha256=d._digest(sorted(ids)))
    return ids, summary


if __name__=="__main__":
    import json
    print(json.dumps(audit_ids()[1], sort_keys=True))
