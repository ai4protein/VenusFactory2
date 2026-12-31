"""Rank six examples across a full wave while preserving the original episode logic."""
from dataclasses import dataclass

from archive_client import need, pack, sha
from split_journals import TRAIN
from prior_pool import previous
import teaching as t
import casebooks as cases

PAGE = 24
WIDTH = 384
CHUNKS = WIDTH // PAGE
need(TRAIN == {"fit": 15, "first": WIDTH, "second": WIDTH} and WIDTH == PAGE * CHUNKS)


def lessons(groups, vectors, marks):
    """Keep exactly the three teaching roles, in their original order."""
    roles = [key for key, count in TRAIN.items() for _ in range(count)]
    required = {str(j) for j, row in enumerate(groups) if row[0] in TRAIN}
    need(required == {str(j) for j in range(len(roles))} == set(vectors) == set(marks))
    result = {k: [] for k in TRAIN}
    owners = {}
    for j, name in enumerate(roles):
        code = str(j)
        role, venue, omit = groups[j]
        need(role == name and type(venue) is int and venue >= 0 and omit is False)
        need(owners.setdefault(venue, name) == name)
        need(set(vectors[code]) == set(marks[code]) == {"support", "target"})
        pair = t.Example(*(t.lists.Marked.load(vectors[code][side], marks[code][side])
                           for side in ("support", "target")))
        result[name].append((venue, pair))
    need(all(group not in owners for _, group, _ in groups[len(roles):]))
    return {name: tuple(items) for name, items in result.items()}


@dataclass(frozen=True, slots=True)
class Entry:
    page: int
    example: cases.Comparison

    def __post_init__(self):
        need(type(self.page) is int and 0 <= self.page < CHUNKS)
        need(type(self.example) is cases.Comparison)

    @property
    def pair(self):
        return PAGE * self.page + self.example.pair

    @property
    def regret(self):
        return self.example.regret

    def location(self):
        return self.pair, self.example.turn, self.example.option

    def priority(self, formula):
        return self.example.priority(formula)

    def message(self):
        return self.example.message()


class LargeWave:
    def __init__(self, fitting, wave):
        need(type(wave) is tuple and len(wave) == WIDTH)
        self.wave = wave
        self.pages = tuple(t.Scores(fitting, wave[j:j + PAGE]) for j in range(0, WIDTH, PAGE))

    def pool(self, menu, reviewer):
        rows, tagged = [], {k: set() for k in cases.FIELDS}
        for j, part in enumerate(self.pages):
            records, events = cases.pool(part, menu, reviewer)
            rows.extend(Entry(j, r) for r in records)
            for kind, positions in events.items():
                tagged[kind].update(j * PAGE + k for k in positions)
        need(len({x.location() for x in rows}) == len(rows))
        return tuple(rows), tagged


def count(experiences, wave):
    need(len(experiences) == 12 and len(wave) == WIDTH)
    results, missing = {}, []
    for kind in cases.FIELDS:
        pairs = set().union(*(entry[kind] for entry in experiences))
        venues = {wave[k][0] for k in pairs}
        results[kind] = [len(pairs), len(venues)]
        if len(pairs) < 6 or len(venues) < 3:
            missing.append(kind)
    return results, missing


def first_wave(programs, scores):
    need(type(scores) is LargeWave)
    observed = [scores.pool(t.offers(programs, b), t.p.INITIAL) for b in t.BLOCKS]
    opportunities, failed = count([events for _, events in observed], scores.wave)
    books = tuple(rows for rows, _ in observed)
    hashes = [sha(pack([(r.location(), r.message(), r.regret) for r in bank])) for bank in books]
    return books, dict(opportunities=opportunities, failed=failed, size=[len(x) for x in books], fingerprints=hashes)
