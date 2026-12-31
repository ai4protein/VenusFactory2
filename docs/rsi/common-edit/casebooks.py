"""Construct the example pool and count distinct decisions seen by each editor."""
from collections import Counter
from dataclasses import dataclass

from literature_http import need, pack, sha
from teaching import BLOCKS, Scores, offers, p
from decision_trace import Episode

ARMS = ("initial", "shared", "paired2", "paired3", "paired4", "paired5", "displaced5", "withheld5", "regret")
OLD = ("matched", "displaced", "withheld")
FIELDS = ("better_install", "worse_install", "better_return", "worse_return",
          "missed", "harmful_install", "harmful_return")


def selectors(series):
    need(len(series) == 36)
    by = {(v["block"], v["arm"]): v["offers"] for v in series}
    need(set(by) == {(b, a) for b in BLOCKS for a in OLD})
    result = []
    for b in BLOCKS:
        need(all(len(by[b, a]) == 5 and by[b, a][0] == by[b, "matched"][0] for a in OLD))
        history = {}
        for a in OLD:
            current = p.INITIAL.select
            for g, rule in enumerate(by[b, a], 1):
                if rule is not None:
                    current = p.Rule.parse(rule).select
                history[a, g] = current
        values = (p.INITIAL.select, *(history["matched", g] for g in range(1, 6)),
                  history["displaced", 5], history["withheld", 5], None)
        result.append(dict(zip(ARMS, values, strict=True)))
    return tuple(result)


@dataclass(frozen=True, slots=True)
class Comparison:
    pair: int
    turn: int
    option: int
    chosen: int
    delta: int
    view: tuple
    regret: int

    def __post_init__(self):
        need(type(self.pair) is int and 0 <= self.pair < 24 and 1 <= self.turn <= 5)
        need(self.option in (1, 2) and self.chosen in (0, 1, 2))
        need(self.option != 2 or self.turn > 1)
        need(type(self.delta) is int and abs(self.delta) <= 2)
        need(type(self.regret) is int and 0 <= self.regret <= 16)
        need(type(self.view) is tuple and len(self.view) == len(p.CREDIT))
        need(all(type(z) is int and abs(z) <= 1000 for z in self.view))
        seen = dict(zip(p.CREDIT, self.view))
        need(seen["r"] == (self.option - 1) * 1000 and seen["w"] == 1000 * (self.chosen == self.option))

    def priority(self, policy):
        if policy is None:
            return self.regret
        need(type(policy) is p.Polynomial and policy.field == "select")
        return policy.score(dict(zip(p.CREDIT, self.view)))

    def message(self):
        return (self.chosen, self.delta, self.view)

    def location(self):
        return self.pair, self.turn, self.option


def observations(step, hits, pair):
    target = tuple(None if k is None else hits[k] for k in step.ranks)
    data = p.after(step.observation.features(), step.memory, target, step.action, 16)
    for opt, view in data.items():
        regret = target[0] - target[opt] if opt == step.action else target[opt] - target[step.action]
        yield Comparison(pair, step.turn, opt, step.action, step.later[opt] - step.later[0],
                         tuple(view[k] for k in p.CREDIT), max(0, regret))


def counts(chosen, values):
    best = max(z for z in values if z is not None)
    change = [0 if v is None else v - values[0] for v in values]
    return (change[1] > 0, change[1] < 0, change[2] > 0, change[2] < 0, chosen == 0 and best > values[0],
            chosen == 1 and change[1] < 0, chosen == 2 and change[2] < 0)


def pool(scores, menu, reviewer):
    need(type(scores) is Scores and len(menu) == 6)
    rows, cases = [], {k: set() for k in FIELDS}
    for idx in range(len(scores.wave)):
        sheets, hits = scores.one(menu, idx)
        episode = Episode(menu, sheets)
        _, steps = episode.run("fixed", reviewer, details=True)
        for step in steps:
            target = tuple(None if k is None else hits[k] for k in step.ranks)
            for field, flag in zip(FIELDS, counts(step.action, target), strict=True):
                if flag:
                    cases[field].add(idx)
            rows.extend(observations(step, hits, idx))
    need(len({r.location() for r in rows}) == len(rows))
    return tuple(rows), cases


def select(rows, priority):
    need(len(rows) == len({r.location() for r in rows}))
    chosen = {}
    for row in sorted(rows, key=lambda v: (-v.priority(priority), *v.location())):
        chosen.setdefault(row.pair, row)
        if len(chosen) == 6:
            break
    need(len(chosen) == 6)
    return tuple(chosen[k] for k in sorted(chosen))


def message(subset):
    return [item.message() for item in subset]


def receipt(chosen):
    return dict(locations=[v.location() for v in chosen], shown=sha(pack(message(chosen))))


def difference(before, after):
    need(len(before) == len(after) == 6)
    common = Counter(message(before)) & Counter(message(after))
    return 6 - sum(common.values())


def counts_by_group(cases, wave):
    need(len(cases) == 12 and len(wave) == 24)
    table, problems = {}, []
    for key in FIELDS:
        pairs = set().union(*(v[key] for v in cases))
        groups = {wave[j][0] for j in pairs}
        table[key] = [len(pairs), len(groups)]
        if len(pairs) < 6 or len(groups) < 3:
            problems.append(key)
    return table, problems


def separation(choices):
    need(len(choices) == 12 and all(set(z) == set(ARMS) for z in choices))
    data, failures = {}, []
    for key in ("shared", "displaced5", "withheld5", "initial", "regret"):
        deltas = [difference(by[key], by["paired5"]) for by in choices]
        n = sum(d >= 2 for d in deltas)
        recent = sum(d >= 2 for d in deltas[6:])
        if n < (6 if key == "shared" else 4):
            failures.append("weak_" + key)
        if key == "shared" and recent < 3:
            failures.append("weak_recent")
        data[key] = dict(different=deltas, sufficient=n, recent=recent)
    return data, failures


def first_wave(programs, scores):
    reports = [pool(scores, offers(programs, b), p.INITIAL) for b in BLOCKS]
    support, problems = counts_by_group([v for rows, v in reports], scores.wave)
    banks = tuple(rows for rows, _ in reports)
    return banks, dict(opportunities=support, failed=problems, size=[len(x) for x in banks],
                       fingerprints=[sha(pack([(r.location(), r.message(), r.regret) for r in x])) for x in banks])


def compare(banks, policies):
    need(len(policies) == len(banks) == 12)
    choices = [{a: select(rows, selectors[a]) for a in ARMS}
               for rows, selectors in zip(banks, policies, strict=True)]
    data, failures = separation(choices)
    shown = [{name: receipt(selected) for name, selected in by.items()} for by in choices]
    return choices, dict(gaps=data, unmet=failures, selections=shown, passed=not failures)
