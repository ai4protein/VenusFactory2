"""Full-information costs for the recorded choices. Aggregate after within-journal pairing."""

from collections import Counter, defaultdict

from decisions import ALL, PATHS, World, restore
from succession import Review
from transport import need
from trial import ACTION, UNIT
from valuation import METHOD, GAP, GATE, SLOTS, gate_values, held, method_values, score
from retrieval import RANGE

SECONDARY = ("first", "five", "pairwise")
EXTRA = ("learning", "link", "novel_learning", "novel_link", "reverse_learning", "reverse_link")
COST = ("decline", "install", "restore")


def detailed(pick, offers):
    """Charge regret to the chosen action. Values are per-journal total numerators."""
    result = [0, 0, 0]
    need(len(offers) == len(pick) == SLOTS)
    for a, values in zip(pick, offers, strict=True):
        result[a] += max(values) - values[a]
    return tuple(-x * SLOTS for x in result)


def combine(point):
    for name, source in zip(
        EXTRA,
        ("cold", "rotated", "novel_cold", "novel_rotated", "reverse_cold", "reverse_rotated"),
        strict=True,
    ):
        ref = source.split("_")[0] if "_" in source else "adapted"
        point[name] = point[ref] - point[source]
    return point


class Prices:
    """Build per-action prices without fitting on subsequent outcomes."""

    def __init__(self, data, groups):
        journals = groups["target"]
        support = [j for b in groups["support"] for j in b]
        observed = {
            k: {j: v[j] if j in support else v[j][:3] for j in support + journals}
            for k, v in data.items()
            if k in ("mrr", "reverse")
        }
        self.world = World(observed, groups)
        self.order = self.world.order
        self.env = self.world.env
        self.held = {k: held(v, self.order) for k, v in data.items()}
        self.main = method_values(self.env.questions, self.held["mrr"])
        self.second = {k: method_values(self.env.questions, self.held[k]) for k in SECONDARY}
        self.approve = gate_values(self.env.probes, self.env.bank, self.main)
        self.changed = method_values(self.world.trials["novel"], self.held["mrr"])
        self.inverse = method_values(self.world.trials["reverse"], self.held["reverse"])
        self.charges = {}
        for label in ALL:
            if label.startswith("novel"):
                self.charges[label] = self.changed
            elif label.startswith("reverse"):
                self.charges[label] = self.inverse
            elif label.endswith("approval"):
                self.charges[label] = self.approve
            else:
                self.charges[label] = self.main
        for j in self.order:
            base = [q.methods for q in self.env.questions[j]]
            for name in ("reused", "recent", "other"):
                need(base == [q.methods for q in self.world.trials[name][j]])
            need([q.methods for q in self.env.probes[j]] == [q.methods for q in self.world.probes[j]])
        self.selectors = {
            j: {k: score(p[j], self.main[j]) * SLOTS for k, p in self.env.bank.items()}
            for j in self.order
        }
        self.methods = {
            j: [sum(self.held["mrr"][j][k]) * SLOTS * SLOTS for k in RANGE] for j in self.order
        }

    def checkpoint(self, compressed, full=True):
        need(set(compressed) == (set(ALL) if full else {"adapted", "cold", "approval"}))
        picks = {k: restore(v, self.order) for k, v in compressed.items()}
        out = {}
        for j in self.order:
            vals = {
                k: score(v[j], self.charges[k][j]) * (1 if k.endswith("approval") else SLOTS)
                for k, v in picks.items()
            }
            a = picks["adapted"][j]
            if full:
                vals.update({k: score(a, seq[j]) * SLOTS for k, seq in self.second.items()})
                combine(vals)
            else:
                vals["learning"] = vals["adapted"] - vals["cold"]
            vals.update(dict(zip(COST, detailed(a, self.main[j]), strict=True)))
            out[j] = vals
        return out

    def single(self, compressed):
        picks = restore(compressed, self.order)
        return {j: score(p, self.main[j]) * SLOTS for j, p in picks.items()}

    def paths(self, trace, results):
        need(set(trace) == set(PATHS) and len(results) == 5)
        paths = {}
        for k, events in trace.items():
            seq = {}
            for j, entries in zip(self.order, events, strict=True):
                need(len(entries) == 4)
                state = 0
                route = [0]
                for g, entry in enumerate(entries, 1):
                    v = Review(*entry)
                    need(v.actor == state and v.action in (*ACTION, "failed", "repeat"))
                    need(v.after == {"install": g, "restore": v.previous}.get(v.action, state))
                    need(type(v.after) is int and 0 <= v.after <= g)
                    state = v.after
                    route.append(state)
                seq[j] = [results[g][j]["adapted"] for g in route]
            paths[{"active": "native", "other": "foreign_path"}.get(k, k)] = seq
        return paths


class Catalogue:
    """Report distinct author blocks and journal components alongside unweighted event counts."""

    def __init__(self, size):
        self.size = size
        self.events = Counter()
        self.blocks = defaultdict(set)
        self.journals = defaultdict(set)
        self.sums = Counter()

    def add(self, b, j, key):
        self.events[key] += 1
        self.blocks[key].add(b)
        self.journals[key].add(j)

    def trial(self, b, j, pick, values):
        available = tuple(k for k, y in enumerate(values) if y is not None)
        need(pick in available and 0 in available and 1 <= len(available) <= 3)
        low = GAP * self.size
        actual = values[pick]
        best = max(values[k] for k in available)
        winners = tuple(k for k in available if values[k] == best)
        gap = best - actual
        base = values[0]
        need(all(0 <= values[k] <= self.size * UNIT for k in available))
        self.add(b, j, "offered")
        self.add(b, j, "options_" + str(len(available)))
        for k in available:
            role = ACTION[k]
            self.add(b, j, "legal_" + role)
            if k in winners:
                self.add(b, j, "best_" + role)
                if len(winners) == 1:
                    self.add(b, j, "unique_" + role)
                    if len(available) > 1 and all(
                        best - values[i] >= low for i in available if i != k
                    ):
                        self.add(b, j, "clear_" + role)
            if k > 0:
                sign = "better" if values[k] > base else "worse" if values[k] < base else "equal"
                self.add(b, j, f"{role}_{sign}_than_keep")
        if len(winners) > 1:
            self.add(b, j, "tie_best")
        key = ACTION[pick]
        self.add(b, j, "chose_" + key)
        if gap > 0:
            self.add(b, j, "mistake_" + key)
        if gap >= low:
            self.add(b, j, "costly_" + key)
        if actual < base:
            self.add(b, j, "harm_" + key)
        if base - actual >= low:
            self.add(b, j, "costly_harm_" + key)
        if pick == 0:
            gains = [k for k in available if values[k] > base]
            for k in gains:
                self.add(b, j, "declined_better_" + ACTION[k])
            if len(gains) == 2:
                self.add(b, j, "declined_both")
        self.sums["utility"] += actual
        self.sums["best"] += best
        self.sums["keep"] += base
        self.sums["regret_" + key] += gap
        self.sums["gain_" + key] += actual - base

    def export(self):
        x = self.sums
        need(x["best"] - x["utility"] == sum(x["regret_" + k] for k in ACTION))
        need(x["utility"] - x["keep"] == sum(x["gain_" + k] for k in ACTION))
        return dict(
            size=self.size,
            events=dict(self.events),
            sums=dict(x),
            journals={k: len(v) for k, v in self.journals.items()},
            blocks={k: len(v) for k, v in self.blocks.items()},
        )


def log_methods(catalogue, b, order, actions, cost):
    for j, picks in restore(actions, order).items():
        for a, values in zip(picks, cost[j], strict=True):
            catalogue.trial(b, j, a, values)


def log_path(books, b, order, active, results):
    """Forced keeps count in path totals. Only explicit, available choices enter error rates."""
    for j, entries in zip(order, active, strict=True):
        amounts = [v[j]["adapted"] for v in results]
        for g, raw in enumerate(entries, 1):
            report = books[g - 1]
            item = Review(*raw)
            report.add(b, j, "actor_" + str(item.actor))
            report.add(b, j, "active_" + str(item.after))
            report.add(b, j, "rounds")
            if item.action not in ACTION:
                need(item.scores is None and item.action in ("failed", "repeat"))
                report.add(b, j, item.action)
                continue
            ids = (item.actor, g, item.previous)
            need(
                item.scores is not None and len(item.scores) == (3 if item.previous is not None else 2)
            )
            expected = max(item.available, key=lambda k: item.scores[k])
            need(ACTION[expected] == item.action and ids[expected] == item.after)
            gains = [
                amounts[ids[i]] // SLOTS if i in item.available else None
                for i in range(len(item.scores))
            ]
            report.add(b, j, "judge_" + str(item.actor))
            report.trial(b, j, expected, gains)


def ledger():
    return dict(
        methods=[Catalogue(METHOD) for _ in range(5)],
        approvals=[Catalogue(GATE) for _ in range(5)],
        native=[Catalogue(GATE) for _ in range(4)],
    )
