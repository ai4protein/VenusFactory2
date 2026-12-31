"""Pool by article position and repeat all exclusions across both collection waves."""
import gc
import json
import sys
import zlib

import extend_records as ext
import screen_records as base
from calendar_counts import ROOT, digest, need, pack, write

LOCK = ROOT/"pooled_screen.lock"
REPORT = ROOT/"pooled_eligibility.json"
CACHE = base.FOLDER/"pooled.dat"
PROTOCOL = ("extension.lock", "eligibility.lock", "eligibility.json", "pooled_screen.py",
            "test_pooled_screen.py", "screen_records.py", "past_identity.py", "EXPANSION.md")


def method():
    need(base.LOCK.read_bytes() == pack(base.inputs()))
    need(ext.LOCK.read_bytes() == pack(ext.fingerprint()))
    files = {}
    for f in PROTOCOL:
        p = ROOT/f
        need(p.resolve() == p)
        files[f] = digest(p.read_bytes())
    return dict(files=files, historical=base.HISTORY, original=len(ext.first.GRID)*30_000,
                boundaries=[0, len(ext.first.GRID)*30_000, ext.N], total=ext.N,
                ordered_exclusions=list(base.FIELDS))


def original_survival(old, pooled, start):
    early = {row[0] for _, _, group in old for row in group}
    combined = {slot for series in pooled.values() for slot, *_ in series}
    need(len(early) == sum(len(v) for _, _, v in old))
    need(len(combined) == sum(len(v) for v in pooled.values()))
    need(all(0 <= n < start for n in early))
    need(all(0 <= n < ext.N for n in combined))
    kept = {n for n in combined if n < start}
    need(kept <= early)
    return dict(initial=len(early), retained=len(kept), removed=len(early-kept),
                added=len(combined-kept))


def data():
    pages = ext.public()
    sampled = json.loads(ext.SUMMARY.read_bytes())
    originals, first_report = base.inspect()
    prior, known, names, inventory = base.past.earlier()
    need(digest(pack(inventory)) == base.HISTORY == first_report["prior"])
    blocked = names | known.authors
    need(len(blocked) == first_report["excluded_signatures"])
    pilot = json.loads(ext.first.c.REPORT.read_bytes())["parts"]
    need(len({p["source"] for p in (*pages, *prior, *pilot)}) == 252+249+6)
    known.aliases.update(base.pilot_hashes())
    print("signature exclusions", len(blocked), flush=True)
    counts, views, eligible, collisions = base.filter_candidates(ext.scan(pages), known, blocked)
    need(set(views) == set(eligible))
    total = sampled["flow"]["projected"]
    need(sum(counts.values())+len(views) == total)
    print("checking all", ext.N, "positions for duplicates", flush=True)
    for slot, row in ext.scan(pages):
        collisions.scan(slot, row)
    within = len(collisions.taken)
    print("checking previous records", len(prior), flush=True)
    for slot, row in base.past.src.stream(prior):
        collisions.scan(-1-slot, row)
    collisions.holders.clear()
    gc.collect()
    older = base.h.inventory(list(views.values()))
    removed, repeated, archived = base.remove_others(views, collisions, older)
    counts.update(removed.values())
    del views, collisions, older
    groups, years = base.retained(eligible, removed, known.journals)
    change = original_survival(originals, groups, len(ext.first.GRID)*30_000)
    need(change["initial"] == first_report["flow"]["eligible"])
    counts["eligible"] = sum(years.values())
    need(change["retained"]+change["added"] == counts["eligible"])
    need(sum(counts.values()) == total and set(counts) <= set(base.FIELDS))
    raw = base.encode(groups)
    report = dict(method=digest(LOCK.read_bytes()), collection=digest(ext.SUMMARY.read_bytes()),
                  prior=base.HISTORY, excluded_signatures=len(blocked), subjects=total,
                  flow={k: counts[k] for k in base.FIELDS}, years=years, frame_change=change,
                  duplicates_within=within, duplicate_keys=repeated, prior_inventory_keys=archived,
                  counts=base.counts(groups), projection=digest(raw), bytes=len(raw))
    return raw, report


def inspect():
    need(LOCK.read_bytes() == pack(method()))
    report = json.loads(REPORT.read_bytes())
    need(report["method"] == digest(LOCK.read_bytes()))
    need(report["collection"] == digest(ext.SUMMARY.read_bytes()))
    need(report["prior"] == base.HISTORY and sum(report["flow"].values()) == report["subjects"])
    need(CACHE.resolve() == CACHE and not CACHE.is_symlink())
    return json.loads(base.unpack(CACHE.read_bytes(), report["bytes"], report["projection"])), report


def main(args):
    base.past.identity_only()
    if args == ["--plan"]:
        need(not any(f.exists() for f in (LOCK, REPORT, CACHE)))
        write(LOCK, method())
        print("pooled screen", digest(LOCK.read_bytes()))
        return
    need(len(args) == 2 and args[0] in ("--screen", "--check"))
    need(args[1] == digest(LOCK.read_bytes()) and LOCK.read_bytes() == pack(method()))
    if args[0] == "--screen":
        need(not CACHE.exists() and not REPORT.exists())
    body, report = data()
    if args[0] == "--screen":
        need(CACHE.resolve() == CACHE)
        with CACHE.open("xb") as f:
            f.write(zlib.compress(body, level=3))
        write(REPORT, report)
    need(pack(report) == REPORT.read_bytes() and body == pack(inspect()[0]))
    print("pooled eligibility", digest(pack(report)), report["flow"], report["frame_change"])


if __name__ == "__main__":
    main(sys.argv[1:])
