"""Pure verification of article allocation from blinded metadata.

The caller supplies the batch after historical identifier exclusions. This
checks the remaining flow and assignment, not upstream source collection.
"""

from hashlib import sha256
from itertools import groupby
import json
import re


_PARTS = ("fit", "development", "calibration", "evaluation")
_DIGIT = ("fit", "fit", "development", "development", "calibration", "calibration",
          "evaluation", "evaluation", "evaluation", "evaluation")
_HASH = re.compile("[a-f0-9]{64}")
_ARTICLE = re.compile("[1-9][0-9]{0,8}")


def _require(ok, field):
    if not ok:
        raise ValueError("Invalid journal allocation: " + field)


def _encoded(value):
    try:
        return json.dumps(value, allow_nan=False, sort_keys=True, separators=(",", ":")).encode()
    except (TypeError, ValueError) as exc:
        raise ValueError("Malformed allocation report") from exc


def _pin(value):
    return sha256(_encoded(value)).hexdigest()


def _repeat_rows(rows, field):
    # Mark every member of a collision, even if its partner is excluded
    # earlier for a missing date, missing venue, or prior title.
    seen, repeated = set(), set()
    for row in rows.values():
        key = row[field]
        if key:
            if key in seen:
                repeated.add(key)
            seen.add(key)
    return {i for i, row in rows.items() if row[field] in repeated}


def _part(key):
    return _DIGIT[int.from_bytes(bytes.fromhex(key), "big") % 10]


def _check_inputs(batch, prior_titles, rows):
    _require(type(batch) is list and all(type(i) is str and _ARTICLE.fullmatch(i)
                                        for i in batch), "identifier format")
    _require(len(set(batch)) == len(batch), "duplicate request")
    _require(type(prior_titles) in (set, frozenset) and
             all(type(x) is str and _HASH.fullmatch(x) for x in prior_titles), "prior titles")
    _require(type(rows) is dict and rows.keys() <= set(batch), "unexpected response")
    for fields in rows.values():
        _require(type(fields) in (list, tuple) and len(fields) == 4, "metadata row")
        year = fields[0]
        _require(year is None or (type(year) is int and 1800 <= year <= 2026), "year")
        _require(all(type(x) is str and (not x or _HASH.fullmatch(x)) for x in fields[1:]),
                 "metadata digest")


def verify_assignment(batch, prior_titles, rows, reported, groups) -> None:
    """Reconstruct ordered exclusions, journal calendars and membership hashes."""
    _check_inputs(batch, prior_titles, rows)
    _require(type(reported) is dict and type(groups) is dict, "reports")
    titles = _repeat_rows(rows, 2)
    dois = _repeat_rows(rows, 3)
    remaining = set(batch)
    masks = {
        "absent": remaining.difference(rows),
        "date": {i for i, row in rows.items() if row[0] is None},
        "venue": {i for i, row in rows.items() if not row[1]},
        "title": {i for i, row in rows.items() if not row[2]},
        "prior_title": {i for i, row in rows.items() if row[2] in prior_titles},
        "repeated_title": titles,
        "repeated_doi": dois,
    }
    excluded = {}
    for reason, mask in masks.items():
        removed = len(remaining & mask)
        if removed:
            excluded[reason] = removed
        remaining -= mask
    _require(len(remaining) + sum(excluded.values()) == len(batch), "exclusion total")

    # Reconstruct members in lexical identifier order, independently of
    # the input request order. Keep repeated year profiles as separate journals.
    members = {part: [] for part in _PARTS}
    for i in sorted(remaining):
        record = rows[i]
        members[_part(record[1])].append([i, *record])
    for column in (0, 2, 3, 4):
        used = set()
        for records in members.values():
            keys = {r[column] for r in records if r[column]}
            _require(used.isdisjoint(keys), "overlapping partitions")
            used.update(keys)

    years = sorted((rows[i][1], rows[i][0]) for i in remaining)
    expected = {part: [] for part in _PARTS}
    for key, journal in groupby(years, key=lambda item: item[0]):
        calendar = [[year, sum(1 for _ in papers)]
                    for year, papers in groupby(journal, key=lambda item: item[1])]
        expected[_part(key)].append(calendar)
    _require(_encoded(groups) == _encoded(expected), "calendar")
    values = dict(queried=len(batch), returned=len(rows), kept=len(remaining),
                  excluded=excluded, missing_doi=sum(not rows[i][3] for i in remaining),
                  repeated_title_rows=len(titles), repeated_doi_rows=len(dois),
                  fingerprints={p: _pin(ids) for p, ids in members.items()})
    if "groups_pin" in reported:
        values["groups_pin"] = _pin(expected)
    for field, correct in values.items():
        _require(field in reported and _encoded(reported[field]) == _encoded(correct), field)
