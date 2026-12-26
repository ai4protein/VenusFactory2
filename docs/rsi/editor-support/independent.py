"""Independent integer replay of the editor-support diagnostic.

Only four already published development years are read. No results are
loaded here: the caller supplies the record to check. No runtime imports.
"""
from collections import defaultdict
from hashlib import sha256
from itertools import product
import json
from pathlib import Path


_ROOT = Path(__file__).resolve().parents[1]
_FILES = (
    ("direct-review", "0c54d9da0a31c73e00ed3ef937cc8ee2fdbbe3b51dd455bb67fd3f77897ef05a"),
    ("generator-inheritance", "97f0908f5b47dbc85914e1245aa74a677b8c39bd0cd18d7e5e9562812dc8121c"),
    ("trial-learning", "303a63fe36fe5ce722dd52c36c756e4b3fa19032fe4542d64becd9f06986e678"),
)
_TARGETS = ((20, 0), (0, 0), (10, 0), (10, 2), (10, -2))
_GRID = tuple(product(range(21), range(-4, 5)))


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _panels():
    inputs = []
    for directory, expected in _FILES:
        raw = (_ROOT / directory / "panel.json").read_bytes().replace(b"\r\n", b"\n")
        _require(sha256(raw).hexdigest() == expected, f"{directory} panel changed")
        inputs.append(json.loads(raw))
    direct, inherited, trial = inputs
    return {**direct, "2024": inherited, "2025": trial}


def _order(prefix, ids):
    return sorted(ids, key=lambda x: sha256(f"{prefix}|{x}".encode("ascii")).digest())


def _blocks(year, panel):
    groups = {group["topic"]: group["reviews"] for group in panel["rows"]}
    expected = {"2022": 87, "2023": 90, "2024": 89, "2025": 89}[year]
    _require(len(panel["rows"]) == expected and set(groups) == set(range(1, expected + 1)),
             "group identifiers")
    ordered = _order(f"vf-operator-split-v1|{year}", groups)
    # The common unit below is one hit / (918 * 35). Scale all three
    # averages to this unit before applying either threshold.
    prior = [0] * 16
    for topic in ordered[:17]:
        for query in groups[topic]:
            for pool in query:
                for r, credit in enumerate(pool):
                    prior[r] += credit // 1000
    for left, right in [(17, 27)] + [(i, i + 12) for i in range(27, 87, 12)]:
        cases = []
        for topic in ordered[left:right]:
            for q, query in enumerate(groups[topic]):
                ranks = iter(_order(f"vf-editor-support|{year}|{topic}|{q}", range(16)))
                for incumbent, alternative in zip(ranks, ranks, strict=True):
                    hits = [(pool[alternative] - pool[incumbent]) // 1000 for pool in query]
                    g = (prior[alternative] - prior[incumbent]) * 35
                    a = sum(hits[:5]) * 7 * 918
                    d = sum(hits[:7]) * 5 * 918
                    cases.append((topic, g, a, d, sum(hits[5:7]), sum(hits[7:])))
        _require(len(cases) == (right - left)*48, "pair count")
        yield _Block(cases)


def _action(j, k, g, a, d):
    if j*g + (20-j)*a + 5*k*abs(g-a) <= 0:
        return 0
    return 2 if j*g + (20-j)*d > 0 else 1


def _pay(action, b, c):
    return 0 if action == 0 else b if action == 1 else b+c


class _Block:
    """One set of realized opportunities, retaining all actions including ties."""

    def __init__(self, cases):
        self.topic, _, _, _, self.b, self.c = zip(*cases, strict=True)
        self.actions = {}
        self.scores = {}
        for j, k in _GRID:
            codes = bytes(_action(j, k, g, a, d) for _, g, a, d, _, _ in cases)
            self.actions[j, k] = codes
            self.scores[j, k] = sum(map(_pay, codes, self.b, self.c))

    def displaced(self, start):
        # Moving a terminal outcome can affect only the payoff of an A.
        # Compute the difference from each intact score without refitting
        # a decision or changing a trial outcome.
        strata = defaultdict(list)
        for i, key in enumerate(zip(self.topic, self.actions[start], strict=True)):
            strata[key].append(i)
        shifts = []
        for positions in strata.values():
            for offset, i in enumerate(positions):
                successor = positions[(offset+1) % len(positions)]
                shifts.append((i, self.c[successor] - self.c[i]))
        return {point: self.scores[point] + sum(delta for i, delta in shifts if codes[i] == 2)
                for point, codes in self.actions.items()}

    def profile(self, start, point):
        old, new = self.actions[start], self.actions[point]
        actions, errors, ties = ([0, 0, 0] for _ in range(3))
        changed = won = lost = benefit = cost = 0
        for before, after, b, c in zip(old, new, self.b, self.c, strict=True):
            actions[after] += 1
            errors[after] += (c < 0 if after == 2 else c > 0)
            ties[after] += c == 0
            changed += before != after
            value = _pay(after, b, c) - _pay(before, b, c)
            if value > 0:
                won += 1
                benefit += value
            elif value < 0:
                lost += 1
                cost -= value
        _require(self.scores[start] + benefit - cost == self.scores[point], "return identity")
        return dict(j=point[0], k=point[1], score=self.scores[point], actions=actions,
                    errors=errors, ties=ties, changed=changed, won=won, lost=lost,
                    benefit=benefit, cost=cost)


def _choices(previous, current, start):
    # Manhattan distance in the actual coefficients, multiplied by 20.
    ordered = sorted(_GRID, key=lambda p: (abs(p[0]-start[0]) + 5*abs(p[1]-start[1]), *p))
    axis = [p for p in ordered if p[1] == start[1]]
    return dict(start=start, axis=max(axis, key=previous.scores.get),
                full=max(ordered, key=previous.scores.get),
                rotate=max(ordered, key=previous.displaced(start).get),
                ceiling=max(ordered, key=current.scores.get))


def _check(actual, expected, label):
    for name, value in expected.items():
        observed = actual[name]
        if isinstance(value, list):
            _require(type(observed) is list and all(type(v) is int for v in observed),
                     f"{label} {name} vector")
        else:
            _require(type(observed) is int, f"{label} {name} integer")
        _require(observed == value, f"{label} {name} differs")


def _year(blocks, record, year):
    history, *evaluation = blocks
    aggregate = dict.fromkeys(_GRID, 0)
    always = 0
    snapshots = record["snapshots"]
    _require(len(snapshots) == len(evaluation) == 5, f"{year} scoring blocks")
    for i, (current, observed) in enumerate(zip(evaluation, snapshots, strict=True), 1):
        _require(len(observed) == len(_TARGETS), f"{year} block {i} targets")
        for start, item in zip(_TARGETS, observed, strict=True):
            for driver, point in _choices(history, current, start).items():
                _check(item[driver], current.profile(start, point),
                       f"{year} block {i} target {start} {driver}")
        for point in aggregate:
            aggregate[point] += current.scores[point]
        always += sum(current.b) + sum(current.c)
        history = current
    winner = max(_GRID, key=aggregate.get)  # Already ordered by j and k.
    _check(record["overall_best"], dict(j=winner[0], k=winner[1], score=aggregate[winner]),
           f"{year} best")
    _check(record, dict(always=always), str(year))


def verify(results):
    """Check 20 blocks of 576 decisions each under 25 target/driver pairs."""
    records = {str(key): record for key, record in results["years"].items()}
    panels = _panels()
    _require(len(results["years"]) == 4 and set(records) == set(panels), "years")
    for year, panel in panels.items():
        _year(_blocks(year, panel), records[year], year)
    return dict(verified=True, years=4, blocks=20, targets=100, profiles=500,
                decisions=288000, overall_best=4, always=4)
