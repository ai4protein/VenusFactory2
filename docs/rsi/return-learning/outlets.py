"""Outcome-blind selection of twelve ordered papers per journal.

The input is the joint clean pool from intake.eligible. Outlet identities,
article identifiers and author signatures stay local to the selection.
"""
from datetime import date
from hashlib import sha256
from itertools import combinations


def _tag(*parts):
    return sha256("|".join(parts).encode()).hexdigest()


def _strings(items):
    return all(type(x) is str and x for x in items)


def _order(pool):
    """Check metadata and rank eligible journals without inspecting either label."""
    if not isinstance(pool, dict):
        raise ValueError("Expected a clean outlet pool")
    serials, names, articles = set(), set(), set()
    ranked = []
    for outlet, records in pool.items():
        if (type(outlet) is not tuple or len(outlet) != 2 or not _strings(outlet)
                or outlet[0] in serials or outlet[1] in names):
            raise ValueError("Expected unique outlet identifiers and names")
        serials.add(outlet[0])
        names.add(outlet[1])
        if not isinstance(records, (list, tuple)):
            raise ValueError("Expected a sequence of articles")
        days = set()
        for row in records:
            if not isinstance(row, (list, tuple)) or len(row) != 4:
                raise ValueError("Expected an article record")
            day, number, people = row[0], row[1], row[2]
            if not _strings((day, number)) or number in articles:
                raise ValueError("Expected a date and unique article number")
            try:
                valid = date.fromisoformat(day).isoformat() == day
            except ValueError:
                valid = False
            if not valid:
                raise ValueError("Expected a calendar date in YYYY-MM-DD format")
            if (type(people) is not tuple or not 2 <= len(people) <= 60
                    or not _strings(people) or len(set(people)) != len(people)):
                raise ValueError("Expected distinct author signatures")
            articles.add(number)
            days.add(day)
        if len(days) >= 12:
            ranked.append((len(days), _tag("window-select-v1", *outlet), outlet))
    ranked.sort()
    return [outlet for _, _, outlet in ranked], len(articles)


def _project(records):
    """Read both binary endpoints only for the final twelve papers."""
    counts = [[0]*4, [0]*4]
    for i, row in enumerate(records):
        bits = row[3]
        if (type(bits) is not tuple or len(bits) != 2
                or any(type(x) is not int or x not in (0, 1) for x in bits)):
            raise ValueError("Expected a pair of binary integer labels")
        for j, bit in enumerate(bits):
            counts[j][i//3] += bit
    return counts


def select(pool):
    """Return paired count rows in independent role order and anonymous totals."""
    order, articles = _order(pool)
    audit = dict(outlets=len(pool), articles=articles, candidates=len(order),
                 insufficient_dates=len(pool)-len(order), insufficient_after_conflicts=0,
                 screened=0, same_day=0, across_conflicts=0, within_conflicts=0, discarded=0)
    selected, committed = [], set()
    for outlet in order:
        papers, pending = [], set()
        last_day = None
        for row in sorted(pool[outlet], key=lambda r: (r[0], _tag("window-day-v1", r[1]))):
            audit["screened"] += 1
            if row[0] == last_day:
                audit["same_day"] += 1
                continue
            pairs = set(combinations(sorted(row[2]), 2))
            # A conflict across outlets takes precedence if both tests would fail.
            if not committed.isdisjoint(pairs):
                audit["across_conflicts"] += 1
                continue
            if not pending.isdisjoint(pairs):
                audit["within_conflicts"] += 1
                continue
            papers.append(row)
            pending.update(pairs)
            last_day = row[0]
            if len(papers) == 12:
                break
        if len(papers) == 12:
            committed.update(pending)
            selected.append((outlet, papers))
        else:
            audit["insufficient_after_conflicts"] += 1
            audit["discarded"] += len(papers)

    audit.update(selected=len(selected), excluded=len(pool)-len(selected), used=12*len(selected),
                 conflicts=audit["across_conflicts"] + audit["within_conflicts"])
    selected.sort(key=lambda x: _tag("window-role-v1", *x[0]))
    return [_project(papers) for _, papers in selected], audit
