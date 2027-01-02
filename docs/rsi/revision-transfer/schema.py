"""Allocate independent publication lists using only first-version metadata."""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, timedelta

from source import SUBJECTS, encoded, require, sha


def order(tag, key):
    return sha(encoded(["alert36", tag, key]).rstrip(b"\n")), key


@dataclass(frozen=True, slots=True)
class Initial:
    field: str
    day: date
    title: int
    abstract: int
    topic: int

    def __post_init__(self):
        require(self.field in SUBJECTS and type(self.day) is date)
        require(self.day.year == 2019 or date(2023, 1, 1) <= self.day <= date(2026, 6, 30))
        require(all(type(v) is int and v > 0 for v in (self.title, self.abstract)))
        require(type(self.topic) is int and self.topic in (0, 1))

    @property
    def stratum(self):
        return self.topic*3 + (self.abstract >= 125) + (self.abstract >= 200)

    @property
    def month(self):
        return self.day.replace(day=1)

    def export(self):
        return [self.field, self.day.isoformat(), self.title, self.abstract, self.topic]


def first_only(data, keep):
    require(keep <= data.keys())
    result = {}
    for w in sorted(keep):
        category, day, (title, abstract, flag, extra) = data[w][1]
        require(flag or extra)
        result[w] = Initial(category, day, title, abstract, flag)
    return result


def split(records):
    fit, waves = [], [[] for _ in range(4)]
    reserve = {field: set() for field in SUBJECTS}
    later = {field: defaultdict(list) for field in SUBJECTS}
    for key, row in records.items():
        yr, mo = row.day.year, row.day.month
        if yr >= 2024:
            later[row.field][row.month].append(key)
        elif row.field == SUBJECTS[0] and yr == 2019 and mo <= 9:
            fit.append(key)
        elif row.field == SUBJECTS[0] and yr == 2023 and mo <= 6:
            offset = (row.day-date(2023, 1, 1)).days
            waves[min(offset//45, 3)].append(key)
        else:
            reserve[row.field].add(key)
    fit.sort(key=lambda k: order("fit", k))
    marker = 2*len(fit)//3
    teaching = [sorted(v, key=lambda k: order("wave", k))[:64] for v in waves]
    held = {field: {} for field in SUBJECTS}
    for field, batches in later.items():
        for month, group in sorted(batches.items()):
            sequence = sorted(group, key=lambda k: order("holdout", k))
            stop = min(16, len(group)//2)
            if stop:
                held[field][month] = sequence[:stop]
            reserve[field].update(sequence[stop:])
    return fit[:marker], fit[marker:], teaching, held, reserve


def match(records, available, group, training):
    goal = records[group[(len(group)-1)//2]].stratum
    time = records[group[0]].month
    def distance(k):
        row = records[k]
        a, b = row.stratum, goal
        mismatch = (a//3 != b//3, abs((a % 3)-(b % 3)))
        if training:
            return *mismatch, order("teach/"+group[0], k)
        return *mismatch, -row.day.toordinal(), order("support", k)
    ready = (key for key in available if records[key].day+timedelta(days=180) < time)
    selected = {}
    for key in sorted(ready, key=distance):
        selected.setdefault(records[key].day, key)
        if len(selected) == 4:
            break
    return [selected[day] for day in sorted(selected)]


def allocate(records):
    fit, bank, teaching, held, reserve = split(records)
    waves = []
    problems = []
    if len(fit) < 60:
        problems.append("fitting sample")
    if len(bank) < 30:
        problems.append("teaching library")
    for pos, keys in enumerate(teaching):
        if len(keys) < 40:
            problems.append(f"teaching wave {pos+1}")
        pairs = [(k, match(records, bank, [k], True)) for k in keys]
        if any(len(v) < 4 for _, v in pairs):
            problems.append(f"teaching days {pos+1}")
        waves.append(pairs)
    comparisons = {}
    summaries = {}
    development = {*fit, *bank, *(k for batch in teaching for k in batch)}
    require(len(development) == len(fit)+len(bank)+sum(map(len, teaching)))
    assigned = set(development)
    for field in SUBJECTS:
        groups = []
        counts = {}
        pool = reserve[field]
        for month, targets in held[field].items():
            counts[month.isoformat()[:7]] = len(targets)
            ordered = sorted(targets, key=lambda k: (records[k].stratum, order("bundle", k)))
            for begin in range(0, len(ordered), 4):
                group = ordered[begin:begin+4]
                support = match(records, pool, group, False)
                pool.difference_update(support)
                require(len(set(group+support)) == len(group)+len(support))
                require(assigned.isdisjoint(group+support))
                assigned.update(group+support)
                groups.append((group, support))
        summary = dict(targets=sum(counts.values()), months=counts, groups=len(groups),
                       observations=sum(len(v) for _, v in groups),
                       unfilled=sum(len(v) != 4 for _, v in groups),
                       sizes=dict(Counter(str(len(row)) for row, _ in groups)),
                       remaining=len(pool))
        for condition, label in ((summary["targets"] >= 230, "targets"), (len(counts) >= 24, "months"),
                                 (len(groups) >= 60, "groups"), (not summary["unfilled"], "support")):
            if not condition:
                problems.append(field+" "+label)
        comparisons[field] = groups
        summaries[field] = summary
    arrangement = dict(fit=fit, bank=bank, waves=waves, fields=comparisons)
    report = dict(fit=len(fit), bank=len(bank), teaching=list(map(len, teaching)), evaluation=summaries,
                  failures=problems, sufficient=not problems, used=len(assigned), unused=len(records)-len(assigned))
    return arrangement, report
