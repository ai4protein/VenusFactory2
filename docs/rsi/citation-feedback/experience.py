"""Author-visible statistics. Keep linked, reassigned and withheld histories separate."""

from dataclasses import dataclass
from fractions import Fraction as Q
from functools import lru_cache

from feasibility import prices, setup
from succession import dossiers, drafts, govern
from transport import need
from trial import ACTION, INITIAL, Memory, UNIT
from valuation import METHOD, GATE, GAP, SLOTS, held, score, unique

ARMS = ("matched", "reassigned", "absent")
AIMS = ("adapted", "learning", "approval", "decline", "install", "restore")
LEVERS = ("partition", "credit", "weight", "choose", "approve")
M = 10000


def rate(num, n):
    return round(Q(num * M, n)) if n else 0


def average(picks, outcomes, size):
    return rate(sum(score(picks[j], v) for j, v in outcomes.items()), len(picks) * SLOTS * size * UNIT)


def shape():
    return dict(
        utility=[0] * 10,
        gate=[0] * 5,
        actions=[[0] * 6 for _ in range(6)],
        bins=[[0] * 6 for _ in range(12)],
        path=[0] * 12,
    )


def coded(report):
    """Fixed-length numeric fields. Spaces and unavailable fields carry no hidden value."""

    def encode(obj):
        if type(obj) is int:
            need(abs(obj) < 100000)
            return f"{obj:+06d}"
        if type(obj) is list:
            return [encode(v) for v in obj]
        return {k: encode(v) for k, v in obj.items()}

    return encode(report)


def describe(questions, picks, scores, prices, size):
    """Rows for keep/replace/restore and, per rival, negative/weak/clear evidence."""
    n = len(questions) * SLOTS
    acts = [[0] * 6 for _ in range(3)]
    bins = [[0] * 6 for _ in range(6)]
    for j, qs in questions.items():
        for q, a, s, y in zip(qs, picks[j], scores[j], prices[j], strict=True):
            need(len(s) == len(y) == len(q.methods) and s.index(max(s)) == a)
            row = acts[a]
            row[0] += 1
            row[1] += int(max(y) - y[a] >= GAP * size)
            row[2] += int(y[0] - y[a] >= GAP * size)
            row[4] += max(y) - y[a]
            row[5] += y[a] - y[0]
            best = unique(y, GAP * size)
            if best is not None:
                acts[best][3] += 1
            for k in range(1, len(s)):
                _, d, se = q.view(k)[:3]
                band = 0 if d <= 0 else 1 if d <= se else 2
                t = bins[(k - 1) * 3 + band]
                t[0] += 1
                t[1] += int(a == k)
                t[2] += d
                t[3] += s[k]
                t[4] += y[k] - y[0]
                t[5] += int(y[k] > y[0])
    for row in acts:
        row[4:] = [rate(x, n * UNIT * size) for x in row[4:]]
    for count in bins:
        h = count[0]
        count[2:5] = [rate(x, h * UNIT * m) for x, m in zip(count[2:5], (1, 1, size), strict=True)]
    return acts, bins


@dataclass(frozen=True)
class Performance:
    actions: dict
    scores: dict
    card: dict
    total: dict


class Wave:
    """One wave has only two ledgers, and no observation is returned to the absent arm."""

    def __init__(self, data, wave, rotate):
        self.channel = "rotated" if rotate else "aligned"
        self.env = setup(data, wave["learn"], wave["assess"], self.channel)
        self.cost, self.meta = prices(self.env, held(data, wave["assess"], rotate))
        self.evaluate = lru_cache(maxsize=40)(self._compute)

    def _compute(self, program):
        state = self.env.practice.adapt(program, self.channel)
        rows = {j: state.decide(q) for j, q in self.env.questions.items()}
        actions = {j: tuple(t.action for t in seq) for j, seq in rows.items()}
        scores = {j: tuple(t.scores for t in seq) for j, seq in rows.items()}
        card = dossiers(self.env.questions, actions, self.env.observed)
        return Performance(
            actions, scores, card, {j: score(v, self.cost[j]) for j, v in actions.items()}
        )

    def path(self, proposals):
        rows = [self.evaluate(p) for p in drafts(proposals)]
        trace = [0] * 12
        for j in self.env.questions:
            result = govern(j, proposals, tuple(v.card[j] for v in rows))
            totals = [v.total[j] for v in rows]
            for turn, review in enumerate(result, 1):
                if not review.available:
                    trace[3] += 1
                    continue
                trace[4] += int(review.actor > 0)
                a = ACTION.index(review.action)
                trace[a] += 1
                targets = [review.actor, turn, review.previous]
                legal = [totals[targets[k]] for k in review.available]
                best = max(legal)
                keep = totals[review.actor]
                received = totals[review.after]
                if 2 in review.available:
                    trace[5] += 1
                    different = totals[review.previous]
                    trace[6] += int(different - keep >= GATE * GAP)
                trace[7 + a] += int(best - received >= GATE * GAP)
                trace[10] += best - received
            last = result[-1].after if result else 0
            trace[11] += totals[last] - totals[0]
        gross = GATE * UNIT * len(self.env.questions)
        trace[10] = rate(trace[10], gross * len(proposals))
        trace[11] = rate(trace[11], gross)
        return trace

    def describe(self, proposals):
        from trial import predict

        env = self.env
        program = drafts(proposals)[-1]
        current = self.evaluate(program)
        picks = current.actions
        cold = predict(Memory(program), env.questions)
        vals = env.bank
        denom = len(picks) * UNIT * GATE
        changed = sum(x != y for j in picks for x, y in zip(picks[j], cold[j], strict=True))
        utility = [len(picks), average(picks, self.cost, METHOD), average(cold, self.cost, METHOD)]
        utility.extend(
            average(vals[k], self.cost, METHOD) for k in ("keep", "root", "audit", "method", "ridge")
        )
        utility.extend(
            (rate(sum(max(v) for items in self.cost.values() for v in items), denom), changed)
        )

        def approvals(p):
            scores = {j: tuple(p.approve(q) for q in qs) for j, qs in env.probes.items()}
            choices = {j: tuple(s.index(max(s)) for s in row) for j, row in scores.items()}
            return choices, scores

        meta, scores = approvals(program)
        base = approvals(INITIAL)[0]
        keep = {j: (0,) * SLOTS for j in meta}
        gate = [average(v, self.meta, GATE) for v in (meta, keep, base)]
        gate.extend(
            [
                rate(sum(max(v) for seq in self.meta.values() for v in seq), denom * SLOTS),
                sum(len(v) == 3 for seq in self.meta.values() for v in seq),
            ]
        )
        a, b = describe(env.questions, picks, current.scores, self.cost, METHOD)
        c, d = describe(env.probes, meta, scores, self.meta, GATE)
        result = dict(utility=utility, gate=gate, actions=a + c, bins=b + d, path=self.path(proposals))
        need(len(str(coded(result))) == len(str(coded(shape()))))
        return result


def feedback(pair, arm, proposals):
    need(arm in ARMS)
    if arm == "absent":
        return shape()
    return pair[int(arm == "reassigned")].describe(proposals)


def context(data, groups):
    return tuple(tuple(Wave(data, w, rot) for rot in (False, True)) for w in groups["waves"])
