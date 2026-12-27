"""Assign entire journals by the 2022 publication calendar, blind to indexing.

The returned panels are private arrays of publication numbers. Only the second
return value (counts and aggregate commitments) is suitable for release.
"""
from collections import Counter
from datetime import date
from hashlib import sha256
import json
import re


COUNTS = (16, 12, 8, 6, 4, 2, 1)
SALT = "lag-panel-v1/"
ORIGIN = date(2021, 12, 31)
WINDOWS = ((1, 37),) + tuple((start, start+7) for start in range(46, 351, 16))


def _digest(obj):
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n"
    return sha256(raw.encode("ascii")).hexdigest()


def _assign(day):
    """A nonnegative index denotes a batch, -1 through -21 its following wait."""
    if day <= 37:
        return 0
    if day <= 45:
        return -1
    cycle, offset = divmod(day-46, 16)
    return cycle+1 if offset < 8 else -cycle-2


def _project(rows):
    # Do not copy whole rows, enumerate their fields, or bind them into a digest.
    projected = [(r["number"], r["venue"], r["date"]) for r in rows]
    for number, journal, when in projected:
        if type(number) is not str or not re.fullmatch("[1-9][0-9]{0,10}", number):
            raise ValueError("Expected a canonical MED identifier")
        if type(journal) is not str or not journal.isascii() or not journal.strip():
            raise ValueError("Expected a nonempty journal key")
        if type(when) is not str or not re.fullmatch("2022-[0-9]{2}-[0-9]{2}", when):
            raise ValueError("Expected a 2022 publication date")
    if len({r[0] for r in projected}) != len(projected):
        raise ValueError("Repeated MED identifier")
    return sorted(projected, key=lambda row: int(row[0]))


def allocate(rows):
    """Choose the largest feasible K. Count smaller plans for diagnostics only."""
    projected = _project(rows)
    keys = {venue: int(sha256((SALT+venue).encode("ascii")).hexdigest(), 16)
            for venue in {r[1] for r in projected}}
    active, waits = [], [0]*len(WINDOWS)
    for number, venue, when in projected:
        batch = _assign((date.fromisoformat(when)-ORIGIN).days)
        if batch < 0:
            waits[-batch-1] += 1
        else:
            active.append((number, venue, batch))

    attempts, panels = [], ()
    for k in COUNTS:
        bins = [[[] for _ in WINDOWS] for _ in range(k)]
        for number, venue, batch in active:
            bins[keys[venue] % k][batch].append(number)
        init = [len(p[0]) for p in bins]
        sizes = [len(batch) for p in bins for batch in p[1:]]
        ok = min(init) >= 12 and min(sizes) >= 2
        attempts.append(dict(k=k, feasible=ok, initialization=sum(init), predicted=sum(sizes),
                             minimum_initial=min(init), minimum_window=min(sizes),
                             short_initial=sum(n < 12 for n in init),
                             short_windows=sum(n < 2 for n in sizes),
                             short_panels=sum(len(p[0]) < 12 or any(len(b) < 2 for b in p[1:])
                                              for p in bins)))
        if ok and not panels:
            # Filtering a numerically ordered sequence preserves that order.
            panels = tuple(tuple(tuple(b) for b in p) for p in bins)

    k = len(panels)
    participating = {venue for _, venue, _ in active}
    journal_counts = Counter(keys[v] % k for v in participating) if k else Counter()
    info = dict(panels=k, eligible=len(projected), journals=len(keys),
                active_journals=len(participating), waiting_days=365-sum(b-a+1 for a, b in WINDOWS),
                waiting=sum(waits), waiting_by_interval=waits, active=len(active),
                assigned=sum(len(b) for p in panels for b in p),
                panel_journals=[journal_counts[j] for j in range(k)],
                batch_sizes=[[len(b) for b in p] for p in panels], attempts=attempts,
                source=_digest(projected), fingerprint=_digest(panels))
    return panels, info
