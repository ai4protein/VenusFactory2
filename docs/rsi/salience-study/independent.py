"""Rebuild both eligibility sets from bibliographic projections only.

The annual manifest authenticates each receipt, which binds its inputs file.
Combined projections and outcomes are deliberately outside this audit.
"""
import calendar
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _object(pairs):
    result = dict(pairs)
    _require(len(result) == len(pairs), "duplicate JSON key")
    return result


def _load(path, expected=None):
    raw = path.read_bytes()
    if expected is not None:
        _require(sha256(raw).hexdigest() == expected, f"checksum mismatch: {path.name}")
    return json.loads(raw, object_pairs_hook=_object)


def _pmid(value):
    return (isinstance(value, str) and value.isascii() and value.isdecimal()
            and not value.startswith("0"))


def _digest(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value) is not None


def _roster(base, year):
    union = set()
    for month in range(1, 13):
        document = _load(base / f"{year}-{month:02}.json")
        ids = document["ids"]
        end = calendar.monthrange(year, month)[1]
        expected = f"{year}/{month:02d}/01:{year}/{month:02d}/{end}"
        _require(document.get("period") == expected and document.get("total") == len(ids),
                 "invalid monthly coverage")
        _require(type(ids) is list and all(map(_pmid, ids)) and len(ids) == len(set(ids)),
                 f"invalid month roster {year}-{month:02}")
        union.update(ids)
    annual = _load(base / f"{year}-00.json")
    _require(annual.get("period") == str(year) and annual.get("ids") == [], "annual coverage")
    size = annual["total"]
    ordered = sorted(union, key=int)
    _require(type(size) is int and size == len(ordered) > 0 and
             ordered == _load(base / f"{year}-ids.json"), f"inconsistent {year} roster")
    return ordered


def _pages(base, year):
    ids = _roster(base, year)
    manifest = _load(base / f"{year}-pages.json")
    files = [f"{year}-{i:04}.json" for i in range((len(ids) + 179) // 180)]
    _require(type(manifest) is dict and set(manifest) == set(files)
             and all(map(_digest, manifest.values())), f"invalid {year} page manifest")
    for offset, name in enumerate(files):
        receipt = _load(base / "receipts" / name, manifest[name])
        _require(_digest(receipt["inputs"]), f"missing input checksum: {name}")
        rows = _load(base / "inputs" / name, receipt["inputs"])
        group = ids[180*offset:180*(offset+1)]
        _require(type(rows) is list and [row["id"] for row in rows] == group,
                 f"incorrect input membership or order: {name}")
        yield from rows


def _bibliography(row):
    _require(all(type(row[k]) is bool for k in ("protein", "manual", "complete"))
             and type(row["year"]) is int, "invalid eligibility fields")
    for name in ("journal", "title"):
        _require(row[name] == "" or _digest(row[name]), f"invalid {name} fingerprint")
    doi = row["doi"]
    _require(type(doi) is list and all(map(_digest, doi)) and doi == sorted(set(doi)),
             "invalid DOI list")
    headings = row["topics"]
    _require(type(headings) is list and all(
        type(item) is list and len(item) == 9 and _digest(item[0])
        and all(type(x) is int and x >= 0 for x in item[1:]) for item in headings),
        "invalid heading features")
    keys = [item[0] for item in headings]
    _require(keys == sorted(set(keys)), "repeated or unordered heading")
    return bytes.fromhex(row["title"]), tuple(doi)


def check(history_ids, title_hashes, base):
    """Return canonical PMID sets by year without opening any outcome file."""
    _require(isinstance(history_ids, (set, frozenset)) and all(map(_pmid, history_ids)),
             "expected a set of historical decimal identifiers")
    _require(isinstance(title_hashes, (set, frozenset))
             and all(type(v) is bytes and len(v) == 32 for v in title_hashes),
             "expected a set of historical 32-byte title digests")
    identifiers, titles, dois = Counter(), Counter(), Counter()
    candidates = {2011: {}, 2016: {}}
    for year, selected in candidates.items():
        for row in _pages(Path(base), year):
            pid = row["id"]
            title, aliases = _bibliography(row)
            # Count before screening, including a duplicate in an ineligible row.
            identifiers[pid] += 1
            titles[title] += 1
            dois.update(aliases)
            if (row["protein"] and row["manual"] and row["complete"] and row["journal"]
                    and year <= row["year"] <= year + 2 and len(row["topics"]) >= 2
                    and title and title not in title_hashes and pid not in history_ids):
                selected[pid] = title, aliases
    return {
        year: {pid for pid, (title, aliases) in selected.items()
               if identifiers[pid] == titles[title] == 1
               and all(dois[alias] == 1 for alias in aliases)}
        for year, selected in candidates.items()
    }
