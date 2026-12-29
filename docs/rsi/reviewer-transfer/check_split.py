"""Independent check of article membership, sequence and prior journal exposure."""

from collections import Counter, defaultdict
from datetime import date
from hashlib import sha256


def check(history, windows, groups, seen):
    """Raise ValueError on malformed input or a discrepancy. Read no outcomes."""
    if (type(history) is not list or type(windows) is not list or len(windows) != 2
            or any(type(part) is not list for part in windows)
            or type(groups) is not list or len(groups) != 2
            or any(type(part) is not dict for part in groups)
            or type(seen) is not set):
        raise ValueError("invalid split structure")

    # A current nonempty key must occur exactly once in its field, including
    # history. The same text in two different fields does not link articles.
    columns = {field: Counter() for field in ("i", "t", "d", "c")}
    old = set()
    owners = defaultdict(set)
    for period, rows in enumerate((history, *windows)):
        for row in rows:
            if type(row) is not dict:
                raise ValueError("invalid article")
            for field, counts in columns.items():
                key = row.get(field)
                if type(key) is not str:
                    raise ValueError("invalid article key")
                if key:
                    counts[key] += 1
            aliases = row.get("aliases")
            if type(aliases) is not list or any(type(a) is not str or not a for a in aliases):
                raise ValueError("invalid alias list")
            if not period:
                old.update(aliases)
            elif aliases:
                for alias in aliases:
                    owners[alias].add(aliases[0])

    # Exposure and conflict are separate. Include invalid rows and owners
    # losing all articles, and never drop a journal merely for exposure.
    exposed = {owner for alias in old if alias in owners for owner in owners[alias]}
    if seen != exposed:
        raise ValueError("incorrect history exposure")
    ambiguous = {owner for family in owners.values() if len(family) > 1 for owner in family}

    for index, (start, end) in enumerate(((1980, 1997), (2011, 2017))):
        ordered = defaultdict(list)
        for row in windows[index]:
            if type(row.get("ok")) is not bool or type(row.get("p")) is not str:
                raise ValueError("invalid eligibility fields")
            if not row["ok"] or not row["i"] or not row["t"] or not row["aliases"]:
                continue
            owner = row["aliases"][0]
            if owner in ambiguous or any(row[k] and counts[row[k]] != 1
                                         for k, counts in columns.items()):
                continue
            try:
                day = date.fromisoformat(row["p"])
            except ValueError:
                continue
            if day.isoformat() != row["p"] or not start <= day.year <= end:
                continue
            article = row["i"]
            tie = sha256(("transfer-day/" + article).encode("utf-8")).digest()
            ordered[owner].append((day, tie, article))
        expected = {owner: [i for _, _, i in sorted(entries)]
                    for owner, entries in ordered.items()}
        if expected != groups[index]:
            raise ValueError("incorrect journal membership or order in window " + str(index))
