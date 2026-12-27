"""Check the frozen scope survey offline. Only anonymous projections are read.

Reuse the pre-existing history reader and the reset study's input iterator.
Rebuild the sample, receipt sequence, exclusions and all capacity counts here.
Raw response digests can be checked for presence only. This check does not
re-extract XML, confirm editorial judgments or score any paper.
"""
from bisect import bisect_left
from collections import Counter
from datetime import datetime, timedelta
from hashlib import sha256
from heapq import nsmallest
import json
from pathlib import Path
import re
import sys


HERE = Path(__file__).resolve().parent
PRIVATE = HERE.parents[3] / "index-frame-validation"
RESET = HERE.parent / "reset-study"
# LF-normalized reference files at 10b79b2.
PLAN = "c8131e490f4007157e3698cfaf57a69c16be8d579b1f70894c8e486debc9af99"
FRAME = "7ee4d1e916f1abc4e209ca08a709be632abcc7e760f8d0e23e3f0d610162ac36"
YEARS = "536b70daffff668a9cff703fb00d0c0e9ce2a9c547671aaa9eeb6cad16e10157"
META = "2e7196d1e370bbadb51a6b9973fb61dde935d72ef6f2f81c700883905885dff8"
TREE = "https://nlmpubs.nlm.nih.gov/projects/mesh/2026/xmlmesh/desc2026.gz"
QUERY = ("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?"
         "db=pubmed&tool=VenusFactory2Bibliometrics&retmode=xml&id=")
HASH = re.compile(r"[0-9a-f]{64}")
FLAGS = {"english", "protein", "literal", "manual", "indexed"}


def check(ok, reason):
    if not ok:
        raise ValueError("Scope check failed at " + reason)


def canonical(value):
    return (json.dumps(value, separators=(",", ":"), sort_keys=True, allow_nan=False)
            + "\n").encode("ascii")


def digest(raw):
    return sha256(raw).hexdigest()


def read(path, pin=None, public=False):
    check(path.is_file() and not path.is_symlink(), "required input")
    raw = path.read_bytes()
    if public:
        raw = raw.replace(b"\r\n", b"\n")
    check(pin is None or digest(raw) == pin, "pinned digest")
    return raw


def history(expected):
    sys.path[:0] = [str(RESET), str(HERE.parents[2])]
    import past
    import reset_census

    frozen = json.loads(read(RESET / "identifiers.json", YEARS, public=True))
    prior = past.exclusions()
    check(past.fingerprint(prior) == frozen["history"], "history before reset")
    cache = reset_census.CACHE
    read(cache / "metadata.jsonl", META)
    years = {}
    for year in range(1990, 2008):
        manifest = frozen["year"][str(year)]
        roster = json.loads(read(cache / f"{year}-ids.json", manifest["fingerprint"]))
        check(len(roster) == len(set(roster)) == manifest["annual"], "annual roster")
        years[year] = roster
    before = set().union(*years.values())
    check(len(before) == 312646 and sum(map(len, years.values())) == 320600, "reset years")
    prior[0].update(before)
    for _, row in reset_census.rows(cache, years):
        if row["title"]:
            prior[1].add(bytes.fromhex(row["title"]))
        prior[2].update(row["doi"])
    check(past.fingerprint(prior) == expected, "historical identifiers and aliases")
    return prior


def draw(ids, blocked, frame, size):
    check(len(ids) == frame["unique"] and
          all(isinstance(i, str) and re.fullmatch("[1-9][0-9]{0,9}", i) for i in ids)
          and all(int(a) < int(b) for a, b in zip(ids, ids[1:])), "source order")
    pool = set(ids).difference(blocked)
    check(len(pool) == frame["upper_bound"] >= size and
          len(ids) - len(pool) == frame["excluded"], "historical overlap")
    keys = ((sha256(b"index-scope-v1/" + i.encode("ascii")).digest(), int(i))
            for i in pool)
    return [str(number) for _, number in nsmallest(size, keys)]


def validate(row):
    if row.get("missing") is True or row.get("book") is True:
        check(set(row) in ({"number", "missing"}, {"number", "book"}), "absent fields")
        return
    check(set(row) == FLAGS | {"number", "venue", "title", "year", "doi"}, "fields")
    check(all(type(row[k]) is bool for k in FLAGS), "flags")
    check(row["year"] is None or (type(row["year"]) is int and
                                  0 <= row["year"] < 10000), "year")
    check(all(row[k] == "" or HASH.fullmatch(row[k]) for k in ("venue", "title")),
          "anonymous fields")
    check(row["doi"] == sorted(set(row["doi"])) and
          all(HASH.fullmatch(v) for v in row["doi"]), "DOI keys")


def replay(numbers, events, load):
    """Consume consecutive receipt pairs in prescribed order, including failures."""
    cursor = iter(events)
    previous = None

    def take(page, address):
        nonlocal previous
        for attempt in range(1, 5):
            start, finish = next(cursor, None), next(cursor, None)
            check(start and finish and start["stage"] == "started", "receipt pair")
            for row in (start, finish):
                check(row["page"] == page and row["request"] == digest(address.encode())
                      and type(row["attempt"]) is int and row["attempt"] == attempt,
                      "request identity")
                stamp = datetime.fromisoformat(row["time"])
                check(stamp.utcoffset() == timedelta(0), "receipt time zone")
                if previous is not None:
                    minimum = 0.7 if row is start else 0
                    check((stamp - previous).total_seconds() >= minimum, "receipt chronology")
                previous = stamp
            fields = {"page", "time", "stage", "attempt", "request"}
            check(set(start) == fields, "start fields")
            if finish["stage"] == "interrupted":
                check(set(finish) == fields, "interruption fields")
                continue
            if finish["stage"] == "failed":
                check(set(finish) - {"response"} == fields | {"status", "error"} and
                      finish["status"] not in (401, 403, 404), "failed attempt")
                if "response" in finish:
                    check(HASH.fullmatch(finish["response"]), "failed response")
                continue
            check(finish["stage"] == "success" and
                  set(finish) == fields | {"response", "projection"} and
                  HASH.fullmatch(finish["response"]), "success fields")
            blob = load(page)
            check(digest(blob) == finish["projection"], "page digest")
            values = json.loads(blob)
            check(canonical(values) == blob and isinstance(values, list), "projection encoding")
            return values
        raise ValueError("Unresolved request")

    def batch(name, ids):
        rows = take(name, QUERY + "%2C".join(ids))
        check([r["number"] for r in rows] == ids, "projected identifier order")
        for row in rows:
            validate(row)
        return rows

    branch = take("hierarchy", TREE)
    check(branch == sorted(set(branch)) and len(branch) > 1 and "D011506" in branch,
          "descriptor inventory")
    records = []
    for offset in range(0, len(numbers), 180):
        name = "batch-%04d" % (offset // 180)
        rows = batch(name, numbers[offset:offset + 180])
        missing = [j for j, row in enumerate(rows) if row.get("missing")]
        if missing:
            extra = batch(name + "-missing", [rows[j]["number"] for j in missing])
            for j, replacement in zip(missing, extra, strict=True):
                rows[j] = replacement
        records.extend(rows)
    check(next(cursor, None) is None, "extra receipts")
    return records


def repeated(items):
    seen, duplicates = set(), set()
    for item in items:
        if item in seen:
            duplicates.add(item)
        seen.add(item)
    return duplicates


def summarize(rows, prior):
    """Exclude by sequential set subtraction, counting aliases before exclusions."""
    _, old_titles, old_dois, blocked, trained = prior
    title_collisions = repeated(r["title"] for r in rows if r.get("title"))
    doi_collisions = repeated(v for r in rows for v in r.get("doi", ()))
    remaining = {r["number"]: r for r in rows}
    check(len(remaining) == len(rows), "unique sample")
    flow = {}

    def drop(reason, predicate):
        hits = [i for i, r in remaining.items() if predicate(r)]
        if hits:
            flow[reason] = len(hits)
            for i in hits:
                del remaining[i]

    drop("unavailable", lambda r: "missing" in r or "book" in r)
    drop("language_or_indexing", lambda r: not (r["indexed"] and r["english"]))
    drop("other_subject", lambda r: not r["protein"])
    drop("no_title", lambda r: not r["title"])
    drop("earlier_title", lambda r: bytes.fromhex(r["title"]) in old_titles)
    drop("shared_title", lambda r: r["title"] in title_collisions)
    drop("earlier_doi", lambda r: not old_dois.isdisjoint(r["doi"]))
    drop("shared_doi", lambda r: not doi_collisions.isdisjoint(r["doi"]))
    drop("missing_journal", lambda r: not r["venue"])
    drop("prior_venue", lambda r: r["venue"] in blocked)
    if remaining:
        flow["included"] = len(remaining)

    def stats(group):
        sizes = sorted(Counter(r["venue"] for r in group).values())
        return dict(count=len(group), no_doi=sum(r["doi"] == [] for r in group),
                    no_year=sum(r["year"] is None for r in group),
                    capacity={str(n): len(sizes) - bisect_left(sizes, n)
                              for n in (1, 6, 12, 24, 48)})

    selected = list(remaining.values())
    literal = sum(r["literal"] for r in selected)
    nested = {}
    for name, flag in (("all", None), ("manual", "manual"), ("manual_literal", "literal")):
        if flag:
            selected = [r for r in selected if r[flag]]
        parts = {True: [], False: []}
        for r in selected:
            parts[r["venue"] in trained].append(r)
        nested[name] = dict(overall=stats(selected), fitted=stats(parts[True]),
                            fresh=stats(parts[False]))
    return dict(flow=flow, nested=nested, title_literal=literal,
                missing=sum("missing" in r for r in rows), books=sum("book" in r for r in rows))


def main():
    read(HERE / "PROTEIN_FRAME.md", PLAN, public=True)
    manifest = json.loads(read(HERE / "index_capacity.json", FRAME, public=True))
    folder = PRIVATE / "scope"
    check(not PRIVATE.is_symlink() and not folder.is_symlink(), "indirect inputs")
    log = read(folder / "attempts.jsonl")
    events = [json.loads(line) for line in log.splitlines()]
    check(b"".join(map(canonical, events)) == log, "receipt encoding")
    check(read(HERE / "scope_log.json", public=True) == canonical(events), "public log")
    public = read(HERE / "scope.json", public=True)
    prior = history(manifest["history"])
    projection = read(PRIVATE / "publications.json", manifest["log"][-1]["projected"])
    numbers = draw(json.loads(projection), prior[0], manifest, 36000)
    rows = replay(numbers, events, lambda name: read(folder / (name + ".json")))
    pages = {x["page"] for x in events}
    check({p.stem for p in folder.glob("*.json")} == pages, "unmatched input")
    expected = summarize(rows, prior)
    expected.update(terms=manifest["terms"], requests=dict(Counter(e["stage"] for e in events)),
                    sample=digest(canonical(numbers)), records=digest(canonical(rows)), log=digest(log))
    check(canonical(expected) == public, "public summary")
    print(json.dumps(expected, sort_keys=True))


if __name__ == "__main__":
    main()
