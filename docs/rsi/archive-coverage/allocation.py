"""Label-blind, capacity-prioritized allocation of dated journal samples.

The caller supplies the clean pool from one global intake.eligible pass.
Conflict degrees are fixed before any selection. A separate ordering assigns
roles after all selections. This greedy allocation can leave unmet quotas.
"""
from collections import defaultdict
from fractions import Fraction

import library  # Make the shared intake module available.
import intake


_PILOT = "pilot"
_SUPPORT = 12


def _calendar(years, pilot_years):
    if (len(years) != 7 or not pilot_years
            or any(type(y) is not int or not 1000 <= y <= 9999 for y in years + pilot_years)
            or tuple(sorted(set(years))) != years or max(pilot_years) >= years[0]
            or len(set(pilot_years)) != len(pilot_years)):
        raise ValueError("Expected seven increasing years and distinct earlier pilot years")
    return {**{str(y): _PILOT for y in pilot_years}, **{str(y): str(y) for y in years}}


def _candidates(pool, calendar):
    """Index eligible outlet-period pairs without consuming any article labels."""
    outlets = defaultdict(set)
    identities = defaultdict(set)
    first, shared = {}, defaultdict(set)
    competitors = {}
    for journal, records in pool.items():
        periods = defaultdict(list)
        for day, pmid, names, _ in records:
            period = calendar.get(day[:4])
            if period is not None:
                periods[period].append((day, pmid, names, 0))
        for period, rows in periods.items():
            if len(rows) < 12:
                continue
            result = intake.extract(rows)
            if result is None:
                continue
            key = period, journal
            competitors[key] = set()
            outlets[journal].add(key)
            for identity in enumerate(journal):
                identities[identity].add(key)
            # Only repeated signature pairs need a set of owners.
            for pair in result[1]:
                other = first.setdefault(pair, key)
                if other != key:
                    shared[pair].update((other, key))
    for owners in shared.values():
        for key in owners:
            competitors[key].update(owners)
    # A rival outlet-period counts once, however many signature pairs overlap.
    # Another period of the same outlet is already reflected in its availability.
    for key, rivals in competitors.items():
        rivals.difference_update(outlets[key[1]])
    return outlets, identities, competitors


def _select(pool, calendar, targets, test):
    outlets, identities, competitors = _candidates(pool, calendar)
    available = {period: set() for period in targets}
    chosen = {period: [] for period in targets}
    for key in competitors:
        available[key[0]].add(key)

    def rank(key):
        period, journal = key
        return (len(outlets[journal]), len(competitors[key]),
                intake.tag("archive-pick-v1", period, *journal))

    # Pop from the end in ascending priority order, skipping blocked candidates.
    queues = {p: sorted(keys, key=rank, reverse=True) for p, keys in available.items()}
    counts = {p: len(keys) for p, keys in available.items()}
    ties = {p: intake.tag("archive-period-v1", p) for p in targets}

    def take(period):
        queue = queues[period]
        while queue[-1] not in available[period]:
            queue.pop()
        key = queue.pop()
        journal = key[1]
        chosen[period].append(journal)
        blocked = competitors[key].copy()
        for identity in enumerate(journal):
            blocked.update(identities[identity])
        for rival in blocked:
            available[rival[0]].discard(rival)

    while available[test] and len(chosen[test]) < targets[test]:
        take(test)
    while True:
        remaining = {p: targets[p] - len(chosen[p]) for p in targets
                     if p != test and available[p] and len(chosen[p]) < targets[p]}
        if not remaining:
            break
        take(min(remaining, key=lambda p: (Fraction(len(available[p]), remaining[p]), ties[p])))

    audit = {}
    for p, journals in chosen.items():
        journals.sort(key=lambda j: intake.tag("archive-role-v1", p, *j))
        n, left = len(journals), len(available[p])
        support = 0 if p == _PILOT else min(n, _SUPPORT)
        audit[p] = dict(year=p if p == _PILOT else int(p), candidates=counts[p],
                        selected=n, target=targets[p], support=support, score=n-support,
                        shortfall=targets[p]-n, blocked=counts[p]-n-left, available=left)
    return chosen, audit


def allocate(pool, years, pilot_years):
    """Return anonymous pilot counts, chronological panels and aggregate capacity."""
    years, pilot_years = tuple(years), tuple(pilot_years)
    calendar = _calendar(years, pilot_years)
    test = str(years[-1])
    targets = {_PILOT: 180, **{str(y): _SUPPORT + 24 for y in years[:-1]}, test: _SUPPORT + 120}
    chosen, audit = _select(pool, calendar, targets, test)

    def counts(period):
        # All selections and support positions are fixed before the first real sum.
        values = []
        for journal in chosen[period]:
            rows = [r for r in pool[journal] if calendar.get(r[0][:4]) == period]
            value, _ = intake.extract(rows)
            values.append(value)
        return values

    pilot_records = counts(_PILOT)
    stages = []
    for year in years:
        selected = counts(str(year))
        rows = selected[_SUPPORT:]
        stages.append(dict(year=year, calibration=selected[:_SUPPORT], rows=rows,
                           groups=list(range(len(rows)))))
    return pilot_records, stages, dict(pilot=audit[_PILOT], stages=[audit[str(y)] for y in years])
