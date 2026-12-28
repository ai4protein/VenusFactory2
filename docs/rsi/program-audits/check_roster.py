"""Independent, in-memory verification of label-free publication assignments."""

from datetime import date
from hashlib import sha256
import re


_KEY = re.compile("[0-9a-f]{64}")
_FIELDS = {"i", "t", "d", "j", "p", "x"}


def _require(valid):
    if not valid:
        raise ValueError("Invalid publication projection or roster")


def _key(value, optional=False):
    _require(type(value) is str and ((optional and not value) or _KEY.fullmatch(value)))


def _check_date(value):
    _require(type(value) is str)
    if value:
        # Require a calendar date and reject alternate ISO representations.
        _require(re.fullmatch("[0-9]{4}-[0-9]{2}-[0-9]{2}", value))
        try:
            date.fromisoformat(value)
        except ValueError:
            raise ValueError("Invalid calendar date") from None


def _order(prefix, key):
    return sha256((prefix + key).encode("ascii")).digest()


def check(rows, fit, development) -> None:
    """Verify both complete rosters, including ordering and journal separation."""
    _require(type(rows) is list and type(fit) is list and type(development) is dict)
    seen, collisions = set(), set()
    for row in rows:
        _require(type(row) is dict and row.keys() == _FIELDS)
        for name in ("i", "t", "d", "j"):
            value = row[name]
            _key(value, optional=name != "i")
            if value and name != "j":
                token = (name, value)
                if token in seen:
                    collisions.add(token)
                seen.add(token)
        for name in ("p", "x"):
            _check_date(row[name])

    # Collisions outside the study dates also disqualify otherwise valid rows.
    eligible = {}
    for row in rows:
        if not (row["t"] and row["j"] and "2026-02-01" <= row["p"] <= "2026-07-31"
                and "2026-01-01" <= row["x"] <= "2026-11-30"):
            continue
        if any((name, row[name]) in collisions for name in ("i", "t", "d")):
            continue
        eligible[row["i"]] = (row["j"], row["p"])

    train, later = set(), {}
    for key, (journal, published) in eligible.items():
        part = int(journal, 16) % 5
        if published < "2026-04-01":
            if part == 0:
                train.add(key)
        elif part in (1, 2):
            later.setdefault(journal, set()).add(key)

    for key in fit:
        _key(key)
    _require(fit == sorted(train, key=lambda k: _order("program-fit-01/", k)))
    _require(development.keys() == later.keys())
    fit_journals = {eligible[k][0] for k in fit}
    _require(fit_journals.isdisjoint(development))
    assigned = set(fit)
    for journal, members in development.items():
        _key(journal)
        _require(type(members) is list)
        for key in members:
            _key(key)
            _require(key not in assigned)
            assigned.add(key)
        ordered = sorted(later[journal], key=lambda k: (
            eligible[k][1], _order("program-paper-01/", k)))
        _require(members == ordered)
