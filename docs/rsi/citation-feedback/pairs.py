"""Journal-disjoint, target-disjoint article pairs. No opening of answer keys."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date

from format_pilot import select
from identity import key
from open_data import location
from projection import read_design
from transport import digest, need, pack

PHASES = ("early", "late")
WIDTH = 10
SLOTS = 8


def phase(r):
    return int(r["date"][:4] > "2021")


@dataclass(frozen=True)
class Roster:
    records: dict
    groups: dict
    held: frozenset

    def public(self):
        plans = []
        for j, (p, indices) in self.groups.items():
            plans.append([j, p, indices])
        return dict(
            groups=plans,
            binding=digest(pack([key(location(r["c"])) for r in self.records.values()])),
            excluded=len(self.held),
        )


def schedule(pool):
    pilot = select(pool)
    protected = frozenset(r["cluster"] for r in pilot.values())
    by = defaultdict(lambda: [[], []])
    for r in pool:
        if r["cluster"] not in protected:
            by[r["cluster"]][phase(r)].append(r)
    records, groups = {}, {}
    for series in sorted(by, key=lambda s: key("date-priority-01/" + s)):
        pair = by[series]
        permitted = [p for p, v in enumerate(pair) if len({r["date"] for r in v}) >= 2]
        if not permitted:
            continue
        if len(permitted) == 2:
            p = int(5 * int(key("date-allocation-01/" + series), 16) >= 2 * 2**256)
        else:
            p = permitted[0]
        order = sorted(pair[p], key=lambda r: key("article-queue-01/" + r["i"]))[:WIDTH]
        position = tuple(range(len(records), len(records) + len(order)))
        records.update(zip(position, order, strict=True))
        groups[len(groups)] = p, position
    need(len(records) == len({r["c"] for r in records.values()}))
    return Roster(records, groups, protected)


@dataclass(frozen=True)
class Candidate:
    position: int
    published: date
    authors: frozenset
    serials: frozenset
    publisher: str | None
    targets: tuple


def article(i, record, receipt):
    need(receipt["slot"] == i and receipt["request"] == key(location(record["c"])))
    if receipt.get("reason") != "saved" or receipt["contexts"] < SLOTS:
        return None
    block = read_design(record, receipt)
    markers = block["markers"]
    order = sorted(range(len(markers)), key=lambda k: key("context-01/" + record["i"] + "/" + str(k)))
    return Candidate(
        i,
        date.fromisoformat(record["date"]),
        frozenset(block["authors"]),
        frozenset(block["issn"]) | frozenset(record["serials"]),
        block["publisher"],
        tuple((j, frozenset(markers[j])) for j in order),
    )


def filter_article(c, used_authors, used_serials):
    if c.authors & used_authors:
        return "author"
    if c.serials & used_serials:
        return "prior_serial"
    return None


def select_pair(left, right, taken):
    first, last = sorted((left, right), key=lambda c: c.published)
    if first.published == last.published:
        return "date", None
    if first.authors & last.authors:
        return "author", None
    added = set()
    choices = []
    for paper in (first, last):
        keep = []
        for i, tags in paper.targets:
            if tags.isdisjoint(taken) and tags.isdisjoint(added):
                keep.append(i)
                added.update(tags)
                if len(keep) == SLOTS:
                    break
        if len(keep) != SLOTS:
            return "target", None
        choices.append((paper, keep))
    return "selected", (choices, added)


class Pairs:
    """Advance one candidate per unresolved journal in deterministic rounds."""

    def __init__(self, roster, pool, extractor=article):
        self.roster = roster
        self.extractor = extractor
        self.targets = {key("med/" + r["i"]) for r in pool}
        self.authors = set()
        self.serials = set()
        self.accepted = {}
        self.seen = set()
        self.waiting = defaultdict(list)
        self.publishers = {}
        self.stats = {p: dict(articles=Counter(), pairs=Counter(), rounds=[]) for p in range(2)}

    def wave(self, p, k):
        return [
            ids[k]
            for j, (a, ids) in self.roster.groups.items()
            if a == p and j not in self.accepted and k < len(ids)
        ]

    def admit(self, j, p, record):
        i = record["slot"]
        need(i not in self.seen and j not in self.accepted)
        self.seen.add(i)
        stats = self.stats[p]
        c = self.extractor(i, self.roster.records[i], record)
        if c is None:
            reason = record.get("reason", "transport")
            stats["articles"]["few_contexts" if reason == "saved" else reason] += 1
            return
        block = filter_article(c, self.authors, self.serials)
        stats["articles"][block or "candidate"] += 1
        if block:
            return
        for other in self.waiting[j]:
            block = filter_article(other, self.authors, self.serials)
            if block:
                stats["pairs"]["new_" + block] += 1
                continue
            reason, chosen = select_pair(other, c, self.targets)
            stats["pairs"][reason] += 1
            if chosen is None:
                continue
            papers, added = chosen
            self.targets.update(added)
            methods = []
            for paper, indices in papers:
                self.authors.update(paper.authors)
                self.serials.update(paper.serials)
                methods.append([paper.position, indices])
            self.accepted[j] = dict(group=j, phase=p, papers=methods)
            self.publishers[j] = [paper.publisher for paper, _ in papers]
            return
        self.waiting[j].append(c)

    def advance(self, p, k, events):
        planned = self.wave(p, k)
        need([e["slot"] for e in events] == planned)
        lookup = {ids[k]: j for j, (a, ids) in self.roster.groups.items() if a == p and k < len(ids)}
        before = len(self.accepted)
        for record in events:
            self.admit(lookup[record["slot"]], p, record)
        self.stats[p]["rounds"].append([len(planned), len(self.accepted) - before])

    def result(self, p):
        chosen = [v for v in self.accepted.values() if v["phase"] == p]
        counts = self.stats[p]
        need(len(counts["rounds"]) == WIDTH)
        need(sum(n for n, _ in counts["rounds"]) == sum(counts["articles"].values()))
        need(sum(m for _, m in counts["rounds"]) == len(chosen) == counts["pairs"]["selected"])
        years = Counter()
        for pair in chosen:
            for i, _ in pair["papers"]:
                years[self.roster.records[i]["date"][:4]] += 1
        return dict(
            phase=p,
            planned=sum(q == p for q, _ in self.roster.groups.values()),
            membership=sorted(chosen, key=lambda v: v["group"]),
            used_by_year=years,
            **counts,
        )
