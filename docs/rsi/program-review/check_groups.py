"""Independent in-memory check of journal exclusions, assignment and order."""

from hashlib import sha256


def _require(ok):
    if not ok:
        raise ValueError("Invalid publication grouping")


def _order(prefix, article):
    return sha256((prefix + article).encode("ascii")).digest()


def check(rows, training, journals):
    """Reconstruct exact memberships from all rows, including invalid rows."""
    _require(type(training) is list and type(journals) is dict)
    seen, duplicates = set(), set()
    owner, excluded = {}, set()
    candidates = []
    for row in rows:
        _require(type(row) is dict and type(row.get("ok")) is bool)
        _require(type(row.get("p")) is str)
        for field in ("i", "t", "d", "c"):
            value = row.get(field)
            _require(type(value) is str)
            if value:
                identifier = (field, value)
                if identifier in seen:
                    duplicates.add(identifier)
                seen.add(identifier)

        aliases = row.get("aliases")
        _require(type(aliases) is list and all(type(a) is str and a for a in aliases))
        if not aliases:
            continue
        # Canonical order was determined before hashing. Never sort the hashes.
        canonical = aliases[0]
        for alias in aliases:
            first = owner.setdefault(alias, canonical)
            if first != canonical:
                excluded.update((first, canonical))
        if row["ok"] and row["i"] and row["t"] and row["p"]:
            candidates.append(row)

    fit = []
    groups = {}
    for row in candidates:
        canonical = row["aliases"][0]
        if canonical in excluded or any((f, row[f]) in duplicates for f in "itdc"):
            continue
        if int(canonical, 16) % 8 == 0:
            fit.append(row["i"])
        else:
            groups.setdefault(canonical, []).append((row["p"], row["i"]))

    fit.sort(key=lambda i: _order("judge-train/", i))
    _require(training == fit and groups.keys() == journals.keys())
    for canonical, items in groups.items():
        items.sort(key=lambda item: (item[0], _order("judge-day/", item[1])))
        _require(journals[canonical] == [article for _, article in items])
