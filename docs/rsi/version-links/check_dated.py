"""Audit a closed date-partitioned retrieval, including its original failed prefix.

Uses anonymous projections only. The cursor audit supplies the attempt state
machine and field checks. No collector, source request or outcome is used.
"""
from calendar import monthrange
from collections import Counter
from datetime import date
import json
from pathlib import Path
from urllib.parse import urlencode

import check_collection as cursor
from check_collection import decode, digest, encode, read, require


HERE = Path(__file__).resolve().parent
ARCHIVE = HERE.parents[3]/"version-link-validation"
FAILURE = "2a55a8eec889b274129b6dacbf4acf3aecb2a429cac4039e71d8c82d95e11eb2"
KNOWN = {2019: 4303, 2020: 8167}
FIRST, LAST = date(1000, 1, 1), date(2999, 12, 31)


def annual_query(y):
    return (f"SRC:MED AND HAS_PREPRINT:Y AND PUB_YEAR:{y} "
            "AND (TITLE_ABS:protein OR TITLE_ABS:proteins)")


def exhausted(sequence):
    marker = object()
    require(next(sequence.events, marker) is marker, "unconsumed requests")


def prefix(locked, load):
    """Replay exactly the 50 original pages through the failed boundary."""
    events = locked["attempts"]
    require(len(events) == 100, "original attempt count")
    stream = cursor.Sequence(events, load)
    unique, duplicates = {}, []
    previous = None
    for y, pages in ((2019, 22), (2020, 28)):
        seen, mark = set(), "*"
        for i in range(pages):
            require(mark and mark not in seen, "prefix cursor")
            seen.add(mark)
            page = stream.page(f"med-{y}-{i:04d}", cursor.request_digest(annual_query(y), 200, mark))
            require(page["size"] == KNOWN[y] and len(page["rows"]) == min(200, KNOWN[y]-200*i),
                    "prefix annual counts")
            for j, row in enumerate(page["rows"]):
                cursor.check_record(row, y)
                key = row["number"]
                if key in unique:
                    require(key == previous and unique[key] == row, "conflicting prefix records")
                    duplicates.append((y, i, j))
                else:
                    unique[key] = row
                previous = key
            mark = page["cursor"]
    exhausted(stream)
    require(duplicates == [(2020, 27, 0)] and len(unique) == 9902, "duplicate location")
    expected = dict(attempts=events, distinct=5599, equal_projection=True, page=27, position=0,
                    rows=5600, stage="duplicate_publication", union=digest(encode(unique)),
                    unique_both_years=9902, year=2020)
    require(encode(locked) == encode(expected), "failed prefix summary")
    return unique, stream


def intervals(y):
    yield FIRST, date(y-1, 12, 31)
    for m in range(1, 13):
        yield date(y, m, 1), date(y, m, monthrange(y, m)[1])
    yield date(y+1, 1, 1), LAST


def id_page(stream, name, phrase):
    params = [("query", phrase), ("resultType", "idlist"), ("format", "json"),
              ("pageSize", 1000), ("cursorMark", "*")]
    key = digest((cursor.ENDPOINT+"?"+urlencode(params)).encode("ascii"))
    page = stream.page(name, key)
    require(page["cursor"] == "" and cursor.ids(page["rows"], "MED")
            and len(page["rows"]) == min(1000, page["size"]), "single-page ID roster")
    return page["size"], set(page["rows"])


def calendar_roster(stream, y):
    """Check leaf disjointness, then reconstruct every parent from its leaves."""
    base = annual_query(y)
    n, sample = id_page(stream, f"count-{y}", base)
    if y in KNOWN:
        require(n == KNOWN[y], "changed annual total")
    parents = [(FIRST, LAST, n, sample)]
    pending = list(reversed(list(intervals(y))))
    leaves, slots = [], {}
    while pending:
        lo, hi = pending.pop()
        phrase = f"{base} AND FIRST_PDATE:[{lo} TO {hi}]"
        size, keys = id_page(stream, f"bin-{y}-{lo}-{hi}", phrase)
        require(size <= n, "interval larger than year")
        if size <= 1000:
            require(keys.isdisjoint(slots), "duplicate across intervals")
            for key in keys:
                slots[key] = (y, lo.isoformat(), hi.isoformat())
            leaves.append((lo, hi, keys))
        else:
            require(lo < hi, "unsplittable date")
            parents.append((lo, hi, size, keys))
            middle = (lo.toordinal()+hi.toordinal())//2
            pending.extend([(date.fromordinal(middle+1), hi), (lo, date.fromordinal(middle))])
    require(leaves[0][0] == FIRST and leaves[-1][1] == LAST
            and all(a[1].toordinal()+1 == b[0].toordinal() for a, b in zip(leaves, leaves[1:])),
            "date gaps or overlaps")
    for start, end, count, selected in parents:
        union = set().union(*(keys for lo, hi, keys in leaves if start <= lo and hi <= end))
        require(len(union) == count and selected <= union, "partial roster versus leaf union")
    return slots, dict(count=n, splits=len(parents)-1, leaves=len(leaves))


def exact(stream, source, round_no, requested, roster):
    ordered = sorted(requested)
    result = {}
    for start in range(0, len(ordered), 80):
        keys = ordered[start:start+80]
        phrase = f"SRC:{source} AND (EXT_ID:"+" OR EXT_ID:".join(keys)+")"
        label = f"{source.lower()}-{round_no}-{start//80:04d}"
        page = stream.page(label, cursor.request_digest(phrase, 80, "*"))
        require(page["size"] == len(page["rows"]) <= len(keys), "exact lookup size")
        for row in page["rows"]:
            number = row["number"]
            require(number in keys and number not in result, "wrong or repeated lookup result")
            cursor.check_record(row, roster[number][0] if source == "MED" else None)
            result[number] = row
    stats = dict(pages=(len(ordered)+79)//80, requested=len(ordered), returned=len(result),
                 missing=len(ordered)-len(result))
    return result, stats


def replay(locked, events, original, dated):
    prior, first = prefix(locked, original)
    stream = cursor.Sequence(events, dated)
    stream.previous = first.previous
    roster, annual = {}, {}
    for year in (2019, 2020, 2021):
        items, annual[year] = calendar_roster(stream, year)
        require(set(items).isdisjoint(roster), "duplicate across years")
        roster.update(items)
    require(prior.keys() <= roster.keys(), "earlier record absent from census")
    records, med = exact(stream, "MED", 1, roster.keys()-prior.keys(), roster)
    require(med["missing"] == 0 and prior.keys().isdisjoint(records), "incomplete MED lookup")
    records.update(prior)
    require(records.keys() == roster.keys(), "MED reconciliation")
    papers = []
    for key in sorted(records):
        row = records[key]
        year, lo, hi = roster[key]
        require(row["year"] == year and lo <= row["date"] <= hi, "year or first publication date")
        papers.append(row)

    wanted = {k for row in papers for k in row["links"]}
    require(wanted, "no preprint identifiers")
    preprints, passes = {}, []
    for turn in (1, 2):
        found, stats = exact(stream, "PPR", turn, wanted-preprints.keys(), roster)
        passes.append(stats)
        preprints.update(found)
    exhausted(stream)
    report = dict(med=len(papers), unique_med=len(records), by_year=dict(Counter(r["year"] for r in papers)),
                  ppr_requested=len(wanted), ppr_returned=len(preprints),
                  unresolved=len(wanted)-len(preprints), stages=dict(Counter(e["stage"] for e in events)),
                  literal_title=sum(row["literal"] for row in papers),
                  missing_venue=sum(row["venue"] == "" for row in papers),
                  med_projection=digest(encode(papers)), preprint_projection=digest(encode(preprints)),
                  log=digest(encode(events)), prefix=digest(encode(locked["attempts"])))
    details = dict(reused=len(prior), annual=annual, med_lookup=med, preprint_passes=passes)
    return report, details, first.names, stream.names


def verify(base=HERE, archive=ARCHIVE):
    receipt = read(base/"dated_collection.json").replace(b"\r\n", b"\n")
    events = decode(read(base/"dated_log.json").replace(b"\r\n", b"\n"))
    blob = read(base/"cursor_failure.json").replace(b"\r\n", b"\n")
    require(digest(blob) == FAILURE, "original failure fingerprint")
    locked = decode(blob)
    old, new = archive/"development", archive/"dated"
    require(not archive.is_symlink(), "indirect archive")
    for folder, log in ((old, locked["attempts"]), (new, events)):
        require(not folder.is_symlink()
                and read(folder/"attempts.jsonl") == b"".join(encode(item) for item in log),
                "public and private receipts")
    report, details, old_names, new_names = replay(
        locked, events, lambda k: read(old/(k+".json")), lambda k: read(new/(k+".json")))
    for folder, names in ((old, old_names), (new, new_names)):
        require({p.name for p in folder.iterdir()} == {"attempts.jsonl"} | {n+".json" for n in names},
                "unmatched projection or receipt")
    require(encode(report) == receipt, "published recovery summary")
    return dict(**report, **details)


def verify_closed():
    """Require complete, matching public and private archives before screening."""
    return verify()


if __name__ == "__main__":
    print(json.dumps(verify_closed(), indent=2, sort_keys=True))
