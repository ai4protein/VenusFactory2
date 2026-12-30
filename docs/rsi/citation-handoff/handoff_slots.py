"""Fix the journal and article schedule without any XML or rank-based selection."""
from collections import defaultdict
from dataclasses import dataclass

import handoff_population as _settings
from identity import key
from open_data import location
from transport import digest, need, pack

LIMITS = (220, 1500)
WIDTH = 10


@dataclass(frozen=True)
class Schedule:
    articles: dict
    groups: dict

    def requests(self):
        return {i: key(location(row["c"])) for i, row in self.articles.items()}

    def public(self):
        return {
            "groups": [[j, p, slots] for j, (p, slots) in self.groups.items()],
            "requests": digest(pack(list(self.requests().values()))),
            "metadata_only": [j for j, (p, slots) in self.groups.items()
                              if self.articles[slots[0]]["in_metadata"]],
        }


def select(eligible, limits=LIMITS):
    """Choose journals once. Membership and order do not depend on retrieval."""
    early, late = eligible

    def rank(names, label):
        return sorted(names, key=lambda g: (key("handoff/" + label + "/" + g), g))

    first = rank(early - late, "early") + rank(early & late, "both")
    a = first[:limits[0]]
    b = rank(late - set(a), "late")[:limits[1]]
    need(set(a).isdisjoint(b))
    return a, b


def candidates(group):
    queue = sorted(group, key=lambda r: (key("handoff/paper/" + r["i"]), r["i"]))
    seen = set()
    priority, extras = [], []
    for row in queue:
        day = row["date"]
        (extras if day in seen else priority).append(row)
        seen.add(day)
    need(len(priority) >= 2)
    return (priority + extras)[:WIDTH]


def build(pool, minimum=(36, 128)):
    by = [defaultdict(list), defaultdict(list)]
    for row in pool:
        need(row["withheld"] is False and row["cluster"] and int(row["date"][:4]) in _settings.YEARS)
        by[int(row["date"][:4] > "2021")][row["cluster"]].append(row)
    eligible = [{j for j, rows in part.items() if len({r["date"] for r in rows}) >= 2}
                for part in by]
    records, groups = {}, {}
    for p, selected in enumerate(select(eligible)):
        need(len(selected) >= minimum[p], "insufficient potential journals")
        for group in selected:
            items = candidates(by[p][group])
            need(len({r["in_metadata"] for r in items}) == 1)
            indices = list(range(len(records), len(records) + len(items)))
            records.update(zip(indices, items, strict=True))
            groups[len(groups)] = (p, indices)
    for field in ("i", "c", "d", "t", "ascii"):
        need(len(records) == len({r[field] for r in records.values()}))
    schedule = Schedule(records, groups)
    need(len(set(schedule.requests().values())) == len(records))
    return schedule
