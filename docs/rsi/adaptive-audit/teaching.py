"""A writer sees aggregate reports and selected comparisons from earlier teaching waves."""
from collections import Counter
from dataclasses import dataclass

import rank_data as d
import reference_walk as walk
from rank_data import digest, need, pack, p

ARMS = ("matched", "rotated", "withheld")
GRADED = 12*p.DEN
VIEWS = ("g", "f", "t", "x", "h", "d", "q", "o", "k", "m", "n")
MODES = {
    "aligned": walk.Condition(),
    "empty": walk.Condition(delayed="empty"),
    "shift": walk.Condition(delayed="shift"),
    "first": walk.Condition(query="first"),
    "fixed": walk.Condition(query="fixed"),
    "prior": walk.Condition(gate="prior"),
    "audit": walk.Condition(gate="audit"),
}
PLACES = 4


def mean(nums):
    need(nums and all(type(v) is int for v in nums))
    return round(1_000_000*sum(nums)/(len(nums)*GRADED))


def contribution(held, methods, event, target):
    return tuple(int(held.values(methods[i])[target]) if i >= 0 else None for i in event.methods())


def select_examples(items):
    """At most one comparison per teaching journal in each part of the report."""
    used = set()
    output = []
    for priority, j, turn, role, features in sorted(items, key=lambda x: (-x[0], x[1], x[2], x[3])):
        if j in used:
            continue
        used.add(j)
        output.append(features)
        if len(output) == PLACES:
            break
    return output


def summarize(cases, author):
    notes = Counter()
    value, regret, selected = [], [], []
    for j, turn, item, utility in cases:
        trace = item.step
        action = trace.action
        score = utility[action]
        best = max(v for v in utility if v is not None)
        value.append(score)
        regret.append(best-score)
        notes["gave"+str(action)] += 1
        notes["inferior"] += (score < best)
        notes["keep_missed"] += (action == 0 and score < best)
        notes["install_lost"] += (action == 1 and score < utility[0])
        notes["restore_lost"] += (action == 2 and score < utility[0])
        notes["offers"] += (utility[1] is not None)
        notes["predecessors"] += (utility[2] is not None)
        notes["flat"] += (len(item.view) > 0 and len(set(v for v in trace.observed() if v)) == 1)
        notes["vary"] += len({v for v in utility if v is not None}) > 1
        state = trace[-2:]
        grade = p.after(item.view, state, utility, action, GRADED)
        for i, values in grade.items():
            row = [turn, i, action, *[values[k] for k in VIEWS],
                   p.scaled(trace.subsequent()[i]-trace.subsequent()[0], p.DEN),
                   values["y"], values["j"], values["e"]]
            selected.append((author.select.score(values), j, turn, i, row))
    counts = tuple(notes[k] for k in (
        "gave0", "gave1", "gave2", "inferior", "keep_missed", "install_lost", "restore_lost",
        "offers", "predecessors", "flat", "vary"))
    return dict(mrr=mean(value), regret=mean(regret), counts=list(counts),
                examples=select_examples(selected))


@dataclass(frozen=True, slots=True)
class Report:
    packet: dict
    audit: dict


class Wave:
    """Current teaching journals only. Every assignment, including withheld, is evaluated."""

    def __init__(self, reference, rows, number):
        need(type(number) is int and 1 <= number <= 4)
        self.fit = reference
        self.support = d.Support(rows)
        self.endpoints = d.Endpoint(rows)
        self.number = number
        self.phase = "wave"+str(number)

    def report(self, arm, offers):
        need(len(offers) == self.number and arm in ARMS)
        assignments = walk.programs(offers)
        ranks = tuple(x.rank for x in assignments)
        active = assignments[-1]
        n = self.support.n
        targets = [(i + int(arm == "rotated")) % n for i in range(n)]
        need(set(targets) == set(range(n)))
        record = {}
        packet = dict(wave=self.number, n=n)
        for common in (False, True):
            methods = self.fit.fixed if common else ranks
            setting = "judge" if common else "native"
            diagnostics = {}
            modes = MODES if common else {"aligned": MODES["aligned"]}
            for name, condition in modes.items():
                events, checks = [], []
                for j, target in enumerate(targets):
                    items = walk.simulate(self.fit, self.support, self.phase, j, offers,
                                          condition, common)
                    checks.append([x.step for x in items])
                    for turn, detail in enumerate(items, 1):
                        if common or turn == self.number:
                            u = contribution(self.endpoints, methods, detail.step, target)
                            events.append((j, turn, detail, u))
                need(len(events) == (5 if common else 1)*n)
                record[setting+"_"+name] = digest(pack(checks))
                if name == "aligned":
                    packet[setting] = summarize(events, active)
                else:
                    diagnostics[name] = mean([u[detail.step.action] for _, _, detail, u in events])
            if common:
                packet["ablate"] = diagnostics
        packet["draft"] = [mean([int(self.endpoints.values(m)[t]) for t in targets]) for m in ranks]
        evidence = dict(report=digest(pack(packet)), paths=record,
                        valid=offers[-1] is not None, retained=active.export())
        return Report({} if arm == "withheld" else packet, evidence)
