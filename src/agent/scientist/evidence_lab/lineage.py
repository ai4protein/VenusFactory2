"""A bounded, offline learner for sequential bibliographic ranking.

One rule constructs a distribution over rankers, judges its own trials and
controls the succession of rules. No code, prose or external identifiers from
a suggestion are ever interpreted as actions.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import json

from .feedback_attribution import unique

N = 16
ZERO = (0,) * N
BRANCHES = ("R", "A", "W")
BASE_GATE = [0, 50, 0]
FIELDS = {"hypothesis", "rationale", "falsifier", "program"}
LENGTH = {"generate": 8, "mass": 4, "trial": 8, "review": 9, "gate": 3}


def validate(rule):
    if type(rule) is not dict or set(rule) != set(LENGTH):
        raise ValueError("Incomplete rule")
    for k, n in LENGTH.items():
        a = rule[k]
        if (type(a) is not list or len(a) != n or
                any(type(x) is not int or abs(x) > 100 for x in a)):
            raise ValueError("Invalid integer vector: " + k)
    mass = rule["mass"]
    if min(mass) < 0 or sum(mass) != 100 or mass != sorted(mass, reverse=True):
        raise ValueError("Invalid portfolio")
    if rule["gate"][1] < 0:
        raise ValueError("Invalid gate weight")
    return rule


def parse(raw):
    obj = json.loads(raw, object_pairs_hook=unique)
    if type(obj) is not dict or set(obj) != FIELDS or not all(
            type(v) is str and v.strip() for v in obj.values()):
        raise ValueError("Expected four nonempty fields")
    return validate(json.loads(obj["program"], object_pairs_hook=unique))


def rounded(x, n):
    q, r = divmod(x, n)
    return q + int(2*r > n or (2*r == n and q % 2))


def average(totals, count):
    return [rounded(x, count) for x in totals] if count else ZERO


def dot(a, b):
    return sum(x*y for x, y in zip(a, b, strict=True))


def leader(prior):
    top = max(range(N), key=prior.__getitem__)
    return [100*int(i == top) for i in range(N)]


@dataclass
class Record:
    n: int = 0
    missed: int = 0
    residual: list = field(default_factory=lambda: [0]*N)

    def update(self, mistake, z, first, last):
        self.n += 1
        if mistake:
            self.missed += z
            for j in range(N):
                self.residual[j] += last[j]-first[j]


class Search:
    """Stages expose only the information available when the decision is made."""

    def __init__(self, rule, prior, *, memory=True, withdrawal=True):
        self.rule = validate(rule)
        self.prior = tuple(prior)
        self.current = leader(prior)
        self.remember = memory
        self.withdrawal = withdrawal
        self.errors = {a: Record() for a in BRANCHES}
        self.totals = [0]*N
        self.n = 0
        self.start_review()

    def start_review(self):
        self.local = [0]*N
        self.length = 0
        self.last = ZERO

    def propose(self, first):
        shared = average(self.totals, self.n)
        recent = average(self.local, self.length)
        corrections = [average(r.residual, r.n+2) for r in self.errors.values()]
        features = [self.prior, shared, recent, self.last, first, *corrections]
        scores = [dot(self.rule["generate"], row) for row in zip(*features, strict=True)]
        order = sorted(range(N), key=lambda j: (-scores[j], -self.prior[j], j))
        candidate = [0]*N
        for j, mass in zip(order[:4], self.rule["mass"], strict=True):
            candidate[j] = mass
        delta = [candidate[j]-self.current[j] for j in range(N)]
        projection = [dot(delta, row) for row in features[:3]]
        signals = [rounded(r.missed, r.n+2) for r in self.errors.values()]
        x = dot(delta, first)
        trial = dot(self.rule["trial"], [*projection, x, *signals, 10000]) > 0
        return candidate, delta, projection, signals, x, trial

    def decide(self, offer, second):
        _, delta, projection, signals, x, trial = offer
        y = dot(delta, second)
        if not trial:
            return y, "R"
        score = dot(self.rule["review"], [*projection, x, y, *signals, 10000])
        return y, "A" if not self.withdrawal or score > 0 else "W"

    def observe(self, first, second, last):
        before = self.current
        offer = self.propose(first)
        candidate, delta, _, _, x, trial = offer
        y, action = self.decide(offer, second)
        z = dot(delta, last)
        if action == "A":
            self.current = candidate
        if self.remember:
            error = z < 0 if action == "A" else z > 0
            self.errors[action].update(error, z, first, last)
        for j in range(N):
            total = first[j] + second[j] + last[j]
            self.totals[j] += total
            self.local[j] += total
        self.n += 3
        self.length += 3
        self.last = last
        credit = dot(candidate if trial else before, second) + dot(self.current, last)
        return [before, candidate, x, y, z, action, credit]


def replay(rule, prior, group, *, memory=True, withdrawal=True):
    if len(prior) != N or len(group) != 6:
        raise ValueError("Incomplete prior or group")
    for block in [prior, *(b for review in group for b in review)]:
        if len(block) != N or any(type(v) is not int or not 0 <= v <= 10000 for v in block):
            raise ValueError("Expected integer basis points")
    search = Search(rule, prior, memory=memory, withdrawal=withdrawal)
    log = []
    for review in group:
        if len(review) != 9:
            raise ValueError("Incomplete review")
        search.start_review()
        for j in (0, 3, 6):
            log.append(search.observe(*review[j:j+3]))
    return log


def _moments(values):
    # Multiply both the mean and mean absolute deviation by n squared.
    n = len(values)
    total = sum(values)
    return n*total, sum(abs(n*x-total) for x in values)


def admit(spec, early):
    m, d = _moments(early)
    return 100*m > spec[0]*d


def retain(spec, early, trial):
    _, w, v = spec
    a, da = _moments(early)
    b, db = _moments(trial)
    return 100*(w*a+(100-w)*b) > v*(w*da+(100-w)*db)


def gate(spec, early, trial):
    if (not early or len(early) != len(trial) or len(spec) != 3 or spec[1] < 0 or
            any(type(v) is not int or abs(v)>100 for v in spec)):
        raise ValueError("Invalid gate or unpaired samples")
    if not admit(spec, early):
        return "R"
    return "A" if retain(spec, early, trial) else "W"
