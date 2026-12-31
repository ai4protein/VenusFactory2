"""Score local interventions only after both original evaluations are final."""
from collections import defaultdict
import csv
from fractions import Fraction
from functools import lru_cache
from io import StringIO
from typing import NamedTuple

import intervention as m
import records as r

need = m.need
Case = NamedTuple("Case", [(s, int) for s in m.FIELDS])
STEP = 12 * m.p.DEN
UNIT = (STEP, STEP * 20, STEP * 16)
LABELS = ("best", "miss_both", "miss_offer", "miss_restore", "harm_accept", "harm_restore",
          "other_accept", "other_restore")
ACTIONS = ("keep", "install", "restore")


def label(scores, choice):
    need(choice in (0, 1, 2) and scores[choice] >= 0 and scores[0] >= 0)
    if scores[choice] == max(scores):
        return "best"
    if choice == 0:
        install = scores[1] > scores[0]
        revert = scores[2] > scores[0]
        return "miss_both" if install and revert else "miss_offer" if install else "miss_restore"
    if scores[choice] < scores[0]:
        return "harm_accept" if choice == 1 else "harm_restore"
    return "other_accept" if choice == 1 else "other_restore"


def check_inputs(first, second):
    source = r.load(r.A/"effects.lock", first)
    endpoint = r.load(r.A/"endpoint.lock", source["endpoint"])
    need(endpoint["previous"] == r.pin(r.A/"verified.lock") and endpoint["count"] == 147)
    need(endpoint["files"] == r.keys(r.A/f"questions_endpoint_{k:02d}.json" for k in range(4)))
    need(source["files"]["trajectories.csv"] == r.pin(r.A/"trajectories.csv"))
    transfer = r.load(r.B/"transfer.lock", second)
    proposal = r.load(r.B/"evaluation.lock", transfer["plan"])
    need(proposal["policy"] == r.pin(r.B/"policy.lock"))
    need(proposal["decisions"] == transfer["decisions"] == r.pin(r.B/"routes_verified.lock"))
    need(transfer["outputs"]["by_position.csv"] == r.pin(r.B/"by_position.csv"))
    receipt = r.load(r.B/"endpoint.lock", transfer["endpoint"])
    need(receipt["decisions"] == transfer["decisions"] and receipt["plan"] == r.PROJECTION)
    need(receipt["payload"] == r.pin(r.B/"questions_endpoint.json") and receipt["questions"] == 109)
    headings, ids = r.shards("endpoint")
    need(ids == r.shards("support")[1])
    contexts = r.load(r.B/"questions_endpoint.json")
    panels = [headings, *(contexts[g] for g in m.PANELS[1:])]
    need(tuple(map(len, panels)) == m.JOURNALS)
    need(sum(len(row["held"]) for panel in panels[1:] for row in panel) == 109)
    return panels


def reward_cache(panels):
    """Return exact numerators per support history. Citation histories share a topic mean."""
    np = m.data.np
    sets = []
    for g, journals in enumerate(panels):
        lengths = [len(journal["held"]) for journal in journals]
        need(all(n == 12 if g == 0 else 1 <= n <= 4 for n in lengths))
        pairs = [x for journal in journals for x in journal["held"]]
        matrix = np.array([pair[1] for pair in pairs], dtype=np.int64)
        target = np.array([pair[0] for pair in pairs], dtype=np.int64)
        need(matrix.shape == (len(pairs), 12, 12) and matrix.min() >= 0 and matrix.max() <= 10**6)
        need(target.min() >= 0 and target.max() < 12)
        sets.append((matrix, target, lengths))

    @lru_cache(maxsize=1024)
    def points(g, rule):
        x, y, lengths = sets[g]
        ranks = m.data.ranking(rule, x)
        positions = ranks[np.arange(len(y)), y]
        observed = iter(m.p.RECIPROCAL[int(v)] for v in positions)
        nums = tuple(sum(next(observed) for _ in range(n)) * (12 // n) for n in lengths)
        need(next(observed, None) is None)
        return nums if g == 0 else (sum(nums),) * m.HISTORIES[g]

    return points


def utilities(case, rankings, points):
    def vector(ids):
        return tuple(points(case.panel, rankings[k])[case.support] if k >= 0 else -1 for k in ids)
    before = vector(case[8:11])
    current = vector(case[15:18])
    observed = tuple(m.p.RECIPROCAL[k] if k else -1 for k in case[12:15])
    need(tuple(v >= 0 for v in before) == tuple(v >= 0 for v in observed))
    if case.draft == m.NATIVE:
        need(before[case.previous_action] == current[0])
    return label(observed, case.previous_action), label(before, case.previous_action), before, current


METRICS = (
    "n", "offer", "restore", "previous_offer", "previous_restore", "memory_change",
    "switch", "gain", "loss", "switch_equal", "corrected", "introduced", "best_full",
    "best_alternative", "sum_full", "sum_alternative", "gain_units", "loss_units",
)


def counts(case, k, current):
    actual, other = case.full, case[18+k]
    need(k in range(1, 5) and actual in range(3) and other in range(3))
    a, b, peak = current[actual], current[other], max(current)
    need(min(a, b) >= 0)
    changed = case[23:25] != case[23+2*k:25+2*k]
    need(changed or actual == other)
    values = (1, case.offer >= 0, case.restore >= 0, case.previous_offer >= 0,
              case.previous_restore >= 0, changed, actual != other, a > b, a < b,
              a == b and actual != other, a == peak and b < peak, a < peak and b == peak,
              a == peak, b == peak, a, b, max(0, a-b), max(0, b-a))
    return tuple(map(int, values))


def add(row, item):
    for i, z in enumerate(item):
        row[i] += z


def validate(row):
    d = dict(zip(METRICS, row, strict=True))
    need(d["gain"] + d["loss"] + d["switch_equal"] == d["switch"] <= d["memory_change"] <= d["n"])
    need(d["sum_full"] - d["sum_alternative"] == d["gain_units"] - d["loss_units"])
    need(d["best_full"] - d["best_alternative"] == d["corrected"] - d["introduced"])
    need(d["corrected"] <= d["gain"] and d["introduced"] <= d["loss"])


def identity(x):
    """One actual transfer row per history. A draft is never assigned ordinal six."""
    return (m.PANELS[x.panel], m.ARMS[x.arm], "active" if x.draft == m.NATIVE else str(x.draft))


class Ledger:
    def __init__(self):
        self.total, self.writers, self.turns, self.errors, self.moves = (
            defaultdict(lambda: [0] * len(METRICS)) for _ in range(5))
        self.paths = defaultdict(int)
        self.available = defaultdict(set)

    def include(self, block, x, rankings, rules, points):
        delayed, held, before, current = utilities(x, rankings, points)
        base = identity(x)
        if x.previous_offer >= 0:
            self.available[base].add(rules[x.previous_offer])
        if x.draft in (m.NATIVE, 1):
            targets = self.paths
            name = "native" if x.draft == m.NATIVE else "judge"
            key = (x.panel, block, x.position, x.arm, name)
            if x.turn == 2:
                targets[key, 1] += before[x.previous_action]
            targets[key, x.turn] += current[x.full]
        for k, view in enumerate(m.VIEWS[1:], 1):
            key = (*base, view)
            item = counts(x, k, current)
            add(self.total[key], item)
            add(self.writers[(*key, block)], item)
            add(self.turns[(*key, x.turn)], item)
            add(self.errors[(*key, delayed, held)], item)
            add(self.moves[(*key, ACTIONS[x[18+k]], ACTIONS[x.full])], item)

    def reconcile(self):
        """Require exact reproduction of original active scores and the shared G1 judge."""
        rows = list(csv.DictReader(StringIO(r.blob(r.A/"trajectories.csv").decode())))
        need(len(rows) == 18)
        known = set()
        for row in rows:
            arm, t = m.ARMS.index(row["history"]), int(row["generation"])
            known.add((arm, t))
            if t == 0:
                continue
            for role in (["native", "judge"] if t == 1 else ["native"]):
                total = sum(self.value(0, b, 0, arm, role, t) for b in range(12))
                need(row[role] == f"{float(total/12):.9f}")
        need(len(known) == 18)
        seen = set()
        for row in csv.DictReader(StringIO(r.blob(r.B/"by_position.csv").decode())):
            g, i, h = m.PANELS.index(row["topic"]), int(row["block"]), int(row["offset"])
            a, t = m.ARMS.index(row["arm"]), int(row["generation"])
            need(g in (1, 2) and i in range(12) and h in range(6) and t in range(6))
            need((g, i, h, a, t) not in seen)
            seen.add((g, i, h, a, t))
            if t:
                need(self.value(g, i, 0, a, "native", t) == Fraction(int(row["native"]), int(row["denominator"])))
            if t == 1:
                need(self.value(g, i, h, a, "judge", t) == Fraction(int(row["judge"]), int(row["denominator"])))
        need(len(seen) == 2*12*6*3*6)
        return dict(heading_scores=18, citation_scores=2*12*6*3*6, positions=len(seen))

    def value(self, part, block, position, arm, role, t):
        key = (part, block, position, arm, role)
        turns = (t,) if role == "native" else range(1, 6)
        need(all((key, d) in self.paths for d in turns))
        return Fraction(sum(self.paths[key, d] for d in turns), len(turns)*UNIT[part]*m.HISTORIES[part])

    def audit(self):
        need(len(self.total) == 3*3*7*4 and len(self.writers) == len(self.total)*12)
        need(len(self.turns) == len(self.total)*4)
        for key, row in self.total.items():
            g = m.PANELS.index(key[0])
            n = m.HISTORIES[g]*4*12*(1 if key[2] == "active" else m.PLACES[g])
            need(row[0] == n)
            validate(row)
            for section, groups in ((self.writers, ((b,) for b in range(12))),
                                    (self.turns, ((t,) for t in range(2, 6))),
                                    (self.errors, ((i, j) for i in LABELS for j in LABELS)),
                                    (self.moves, ((i, j) for i in ACTIONS for j in ACTIONS))):
                total = [0] * len(METRICS)
                for suffix in groups:
                    entry = section[key+suffix]
                    validate(entry)
                    add(total, entry)
                need(total == row)
        need(len(self.errors) == len(self.total)*64 and len(self.moves) == len(self.total)*9)
