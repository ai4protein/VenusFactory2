"""Two-pass roster and projection for 2022 only. No delay or performance calculations."""
from calendar import monthrange
from collections import Counter
from datetime import date, timedelta
import sys

import lag_frame as frame
from acquire import project
from reader import address, digest, events, request, require, save, wire
from recover import roster

ROOT = frame.PRIVATE/"y2022"
ONE = timedelta(days=1)


def field(article, key):
    value = article.get(key) or ""
    if value:
        require(date.fromisoformat(value).isoformat() == value, "unexpected date format")
    return value


def extract(data):
    rows = []
    for item in data["resultList"]["result"]:
        row = project(item, "MED")
        del row["tokens"]
        row.update(indexed=field(item, "firstIndexDate"),
                   electronic=field(item, "electronicPublicationDate"))
        rows.append(row)
    require(frame.count(data) == len(rows) == len({x["number"] for x in rows}), "core coverage")
    return sorted(rows, key=lambda x: int(x["number"]))


def halves(lo, hi):
    require(lo < hi, "single day exceeds ID limit")
    mid = lo + timedelta(days=(hi-lo).days//2)
    return ((lo, mid), (mid+ONE, hi))


def overfull(day, fetch, size, seen):
    """Use disjoint complements. Include records lacking a creation date."""
    rest = frame.phrase(day, day)
    part = set()
    for i, until in enumerate(("2021-12-31", "2022-01-31", "2022-06-30")):
        field = f"CREATION_DATE:[1000-01-01 TO {until}]"
        key = f"split-{day}-{i}"
        a = fetch(key+"-a", rest+" AND "+field, "idlist", 1000, roster)
        rest += " NOT "+field
        b = fetch(key+"-b", rest, "idlist", 1000, roster)
        left, right = set(a["rows"]), set(b["rows"])
        require(a["size"]+b["size"] == size and len(left) == a["size"]
                and not left & right and not part & (left|right), "creation partition")
        part.update(left)
        seen = seen | right
        if b["size"] == len(right):
            require(seen <= part|right, "lost partial roster")
            return part|right
        size = b["size"]
    raise ValueError("unresolved day")


def scan(lo, hi, fetch, bins):
    page = fetch(f"ids-{lo}-{hi}", frame.phrase(lo, hi), "idlist", 1000, roster)
    seen = set(page["rows"])
    if lo == hi and page["size"] > 1000:
        seen = overfull(lo, fetch, page["size"], seen)
    elif page["size"] > 500 and lo != hi:
        a, b = (scan(*span, fetch, bins) for span in halves(lo, hi))
        require(not a & b and seen <= a|b and len(a|b) == page["size"], "unstable subinterval")
        return a|b
    require(len(seen) == page["size"], "invalid ID set")
    if seen:
        bins.append((lo, hi, tuple(sorted(seen, key=int))))
    return seen


def census(fetch, year_total):
    bins, seen = [], set()
    for month in range(1, 13):
        start = date(2022, month, 1)
        end = date(2022, month, monthrange(2022, month)[1])
        block = scan(start, end, fetch, bins)
        require(not block & seen, "overlapping months")
        seen.update(block)
        print("ID", month, len(seen), flush=True)
    require(len(seen) == year_total, "year total changed")
    return bins


def read_bin(lo, hi, ids, fetch):
    name = f"core-{lo}-{hi}"
    if len(ids) > 500:
        require(lo == hi, "oversize interval")
        rows = []
        for index in range(0, len(ids), 80):
            keys = ids[index:index+80]
            query = "SRC:MED AND (" + " OR ".join("EXT_ID:"+k for k in keys) + ")"
            part = fetch(name+f"-{index}", query, "core", 80, extract)
            require({r["number"] for r in part} == set(keys), "exact request")
            rows.extend(part)
    else:
        rows = fetch(name, frame.phrase(lo, hi), "core", 500, extract)
    require({r["number"] for r in rows} == set(ids) and len(rows) == len(ids), "membership drift")
    require(all(str(lo) <= r["date"] <= str(hi) for r in rows), "date drift")
    return rows


def collect(live=False):
    info, _ = frame.run(False)
    visited = set()

    def fetch(key, query, kind, size, project_fn):
        require(key not in visited, "duplicate request")
        visited.add(key)
        return request(ROOT, key, address(query, kind, size), project_fn, live)

    bins = census(fetch, info["counts"]["2022"])
    rows = []
    for pos, block in enumerate(bins, 1):
        rows.extend(read_bin(*block, fetch))
        if pos % 5 == 0:
            print("verified", pos, len(bins), len(rows), flush=True)
    attempts = events(ROOT)
    require(Counter(x["name"] for x in attempts if x["stage"] == "ok") == Counter(visited),
            "unexpected requests")
    require({p.name for p in ROOT.iterdir()} == {k+".json" for k in visited}|{"attempts.jsonl"},
            "unrecorded projections")
    export = dict(frame=digest(wire(info)), bins=len(bins), projections=digest(wire(rows)),
                  count=len(rows), requests=dict(Counter(x["stage"] for x in attempts)),
                  log=digest(wire(attempts)))
    save(frame.HERE/"lag_log.json", attempts)
    save(frame.HERE/"lag_collection.json", export)
    print(export, flush=True)
    return rows, export


if __name__ == "__main__":
    require(sys.argv[1:] in ([], ["--live"]), "arguments")
    collect(bool(sys.argv[1:]))
