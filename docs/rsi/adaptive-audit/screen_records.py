"""Exclude article aliases, prior authors and records with ambiguous identities."""
from collections import Counter, defaultdict
from dataclasses import dataclass
import gc
import json
import re
import sys
import zlib

import past_identity as past
import collect_records as source
from calendar_counts import PILOT, PRIVATE, ROOT, digest, need, pack, write

h = past.history
old = past.old
FOLDER = PRIVATE / "identity"
IDENTITIES = FOLDER / "assignment.dat"
REPORT = ROOT / "eligibility.json"
LOCK = ROOT / "eligibility.lock"
PROTOCOL = ("ELIGIBILITY.md", "past_identity.py", "screen_records.py", "test_screening.py")
HISTORY = "caf16e28e823264d6c8f79dc886ca95c0aa775d79c802ec24ff2ad558c206268"
FIELDS = ("ambiguous", "prior_author", "prior_record", "duplicate", "inventory", "eligible")


@dataclass(frozen=True, slots=True)
class Candidate:
    slot: int
    year: int
    authors: tuple
    journal: str


def inputs():
    files = {}
    for f in (*PROTOCOL, "collection.lock"):
        p = ROOT / f
        need(p.resolve() == p)
        files[f] = digest(p.read_bytes())
    return dict(files=files, previous=HISTORY, rosters=dict(past.PINS),
                classes=list(FIELDS), grid=list(source.GRID), years=[source.FIRST, source.LAST])


def pilot_hashes():
    values = source.c.progress(source.c.LOG, PILOT, PRIVATE / "calendar")
    need(len(values) == len(PILOT))
    prior = {}
    for item in values:
        p = source.source.path(PRIVATE / "calendar", item["part"])
        keys = json.loads(p.read_bytes())
        need(len(set(keys)) == len(keys) == item["summary"]["records"])
        prior.update(dict.fromkeys(h.compact("r"+v) for v in keys))
    return set(prior)


def scan(pages):
    cursor = 0
    for index, page in enumerate(pages):
        need(page["part"] == source.GRID[index])
        rows = source.recover(page)
        need(page["summary"]["records"] == len(rows) == 30000)
        for row in rows:
            yield cursor, row
            cursor += 1
        del rows
    need(cursor == 2_520_000)


def classify(row, blocked, aliases):
    if len(row[1]) > 1 or len(row[4]) > 1:
        return "ambiguous", None
    if not blocked.isdisjoint(row[-1][1]):
        return "prior_author", None
    item = old.scheduled(row)
    if any(h.compact(k) in aliases for k in h.namespaced(item)):
        return "prior_record", None
    return None, item


def filter_candidates(iterator, known, blocked):
    notes = Counter()
    views = {}
    candidates = {}
    duplicates = old.Multiplicity()
    for slot, row in iterator:
        known.journals.add(row[5])
        if row[-1] is None:
            continue
        reason, record = classify(row, blocked, known.aliases)
        if reason:
            notes[reason] += 1
        else:
            need(slot not in candidates and row[5][0])
            v = row[-1]
            views[slot] = record
            candidates[slot] = Candidate(slot, v[0], tuple(v[1]), row[5][0])
            duplicates.add(slot, row)
    return notes, views, candidates, duplicates


def remove_others(views, duplicates, inventories):
    repeated = Counter()
    archived = Counter()
    excluded = {}
    for slot, item in views.items():
        prior = h.catalogue_hits(item, inventories)
        if slot in duplicates.taken and duplicates.taken[slot]:
            repeated.update(duplicates.taken[slot])
            excluded[slot] = "duplicate"
        elif prior:
            archived.update(set(prior))
            excluded[slot] = "inventory"
    return excluded, repeated, archived


def retained(candidates, rejected, journals):
    grouped = defaultdict(list)
    years = Counter()
    for slot, record in candidates.items():
        if slot in rejected:
            continue
        key = journals.label(record.journal)
        was_seen = bool(journals.labels[key] & past.PAST)
        years[str(record.year)] += 1
        grouped[key].append([slot, record.year, list(record.authors), was_seen])
    return grouped, years


def encode(groups):
    records = []
    for k in sorted(groups):
        group = groups[k]
        modes = {v[3] for v in group}
        need(len(modes) == 1 and len(group) > 0)
        records.append([k, group[0][3], [v[:3] for v in sorted(group)]])
    return pack(records)


def counts(groups):
    table = {}
    for label, first, last in (("early", 2010, 2014), ("late", 2015, 2019), ("all", 2010, 2019)):
        sizes = Counter()
        for series in groups.values():
            count = sum(first <= v[1] <= last for v in series)
            if count:
                sizes["papers"] += count
                sizes["journals"] += 1
            if count >= 24:
                sizes["eligible_before_author_check"] += 1
                sizes["outside_prior_allocations"] += int(not series[0][3])
        table[label] = dict(sizes)
    return table


def build():
    pages = source.public()
    summaries = json.loads(source.SUMMARY.read_bytes())
    historical, known, names, old_summary = past.earlier()
    need(digest(pack(old_summary)) == HISTORY)
    blocked = names | known.authors
    attempts = json.loads(source.c.REPORT.read_bytes())["parts"]
    need(len({p["source"] for p in (*pages, *historical, *attempts)}) == 84+249+6)
    known.aliases.update(pilot_hashes())
    print("history", len(blocked), len(known.aliases), flush=True)
    notes, views, candidates, duplicates = filter_candidates(scan(pages), known, blocked)
    need(set(views) == set(candidates))
    total = summaries["flow"]["projected"]
    need(sum(notes.values())+len(candidates) == total)
    for slot, row in scan(pages):
        duplicates.scan(slot, row)
    current = len(duplicates.taken)
    print("provisional", len(candidates), "within frame", current, flush=True)
    for slot, row in past.src.stream(historical):
        duplicates.scan(-1-slot, row)
    duplicates.holders.clear()
    gc.collect()
    excluded, repeated, archived = remove_others(views, duplicates, h.inventory(list(views.values())))
    notes.update(excluded.values())
    del views, duplicates
    groups, freq = retained(candidates, excluded, known.journals)
    data = encode(groups)
    notes["eligible"] = sum(freq.values())
    need(sum(notes.values()) == total and set(notes).issubset(FIELDS))
    need(sum(map(len, groups.values())) == notes["eligible"])
    report = dict(method=digest(LOCK.read_bytes()), collection=digest(source.SUMMARY.read_bytes()),
                  prior=digest(pack(old_summary)), excluded_signatures=len(blocked),
                  subjects=total, flow={k: notes[k] for k in FIELDS}, years=freq,
                  duplicates_within=current, duplicate_keys=repeated, prior_inventory_keys=archived,
                  counts=counts(groups), projection=digest(data), bytes=len(data))
    return data, report


def inspect():
    need(LOCK.read_bytes() == pack(inputs()))
    info = json.loads(REPORT.read_bytes())
    need(info["method"] == digest(LOCK.read_bytes()))
    need(info["collection"] == digest(source.SUMMARY.read_bytes()))
    need(info["prior"] == HISTORY and sum(info["flow"].values()) == info["subjects"])
    need(IDENTITIES.resolve() == IDENTITIES)
    data = unpack(IDENTITIES.read_bytes(), info["bytes"], info["projection"])
    return json.loads(data), info


def unpack(data, n, fingerprint):
    need(type(n) is int and 0 < n < 700_000_000)
    stream = zlib.decompressobj()
    raw = stream.decompress(data, n+1)
    need(stream.eof and not stream.unused_data and not stream.unconsumed_tail)
    need(len(raw) == n and digest(raw) == fingerprint)
    return raw


def main(argv):
    past.identity_only()
    if argv == ["--plan"]:
        need(not LOCK.exists() and not IDENTITIES.exists() and not REPORT.exists())
        write(LOCK, inputs())
        print("eligibility", digest(LOCK.read_bytes()))
        return
    need(len(argv) == 2 and argv[0] in ("--run", "--verify"))
    need(re.fullmatch("[0-9a-f]{64}", argv[1]) and argv[1] == digest(LOCK.read_bytes()))
    need(LOCK.read_bytes() == pack(inputs()))
    if argv[0] == "--run":
        need(not FOLDER.exists() and not REPORT.exists())
    data, info = build()
    if argv[0] == "--run":
        need(FOLDER.resolve() == FOLDER)
        FOLDER.mkdir()
        with IDENTITIES.open("xb") as q:
            q.write(zlib.compress(data, level=3))
        write(REPORT, info)
    need(pack(info) == REPORT.read_bytes() and data == pack(inspect()[0]))
    print(digest(REPORT.read_bytes()), info["flow"], info["counts"], flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
