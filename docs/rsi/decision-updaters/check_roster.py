"""Independent, label-free check of the fit and development rosters."""

from datetime import date
from hashlib import sha256
import re


def _need(ok):
    if not ok:
        raise ValueError("Invalid projection or roster")


def _date(text):
    _need(type(text) is str)
    if text:
        try:
            parsed = date.fromisoformat(text)
        except ValueError:
            raise ValueError("Invalid date") from None
        _need(text == parsed.isoformat())


def _tie(prefix, key):
    return sha256((prefix + key).encode("ascii")).digest()


def check(rows, fit, dev) -> None:
    """Reconstruct all eligible records before any block or capacity filter."""
    _need(type(rows) is list and type(fit) is list and type(dev) is dict)
    first, conflicts = {}, set()
    for index, row in enumerate(rows):
        _need(type(row) is dict and row.keys() == {"i", "t", "d", "c", "j", "p", "x", "ok"})
        _need(type(row["ok"]) is bool)
        for field in "px":
            _date(row[field])
        for field in "itdcj":
            key = row[field]
            _need(type(key) is str)
            if not key and field != "i":
                continue
            _need(re.fullmatch("[0-9a-f]{64}", key))
            if field != "j":
                previous = first.setdefault((field, key), index)
                if previous != index:
                    conflicts.update((previous, index))

    eligible = {}
    for index, row in enumerate(rows):
        if index in conflicts or not (row["ok"] and row["t"] and row["j"]):
            continue
        if row["p"][:4] == "2009" and row["x"][:4] in ("2009", "2010"):
            eligible[row["i"]] = (row["j"], row["p"])

    training, groups = [], {}
    for key, (journal, _) in eligible.items():
        bucket = int(journal, 16) % 8
        if bucket == 0:
            training.append(key)
        elif bucket <= 4:
            groups.setdefault(journal, []).append(key)
    _need(fit == sorted(training, key=lambda k: _tie("adapt-fit/", k)))
    _need(dev.keys() == groups.keys())
    _need({eligible[k][0] for k in training}.isdisjoint(dev))
    assigned = set(training)
    for journal, members in groups.items():
        expected = sorted(members, key=lambda k: (eligible[k][1], _tie("adapt-time/", k)))
        _need(type(dev[journal]) is list and dev[journal] == expected)
        _need(assigned.isdisjoint(members))
        assigned.update(members)
