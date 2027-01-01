"""Construct numerical evidence for a new programming attempt without raw paper records."""
from collections import Counter
from dataclasses import dataclass

from agent.scientist.evidence_lab import audit_policy as p
from agent.scientist.evidence_lab import forecast_review as q
from agent.scientist.evidence_lab import forecast_trajectory as t
from availability import need, order, pack, sha
import access_opportunities as trials

ARMS = ("paired", "displaced", "withheld")
BLOCKS = 12
EXAMPLES = 8
REFERENCE = p.Rule.parse(dict(rank="100a", probe="100u", install="100g 4m",
                              restore="100g 4m", update="60m 40y", select="100jj 25ee"))


def sequence(generation):
    need(type(generation) is int and generation in range(1, 6))
    blocks = sorted(range(BLOCKS), key=lambda i: order("blocks", generation, i))
    if generation == 1:
        return [[(j, "shared") for j in blocks[i:i+3]] for i in range(0, BLOCKS, 3)]
    arms = sorted(ARMS, key=lambda a: order("arms", generation, a))
    batches = []
    for j, block in enumerate(blocks):
        sequence = [arms[(i+j) % 3] for i in range(3)]
        batches.append([(block, a) for a in sequence])
    return batches


def name(g, block, arm):
    need(type(g) is int and 1 <= g <= 5 and type(block) is int and 0 <= block < BLOCKS)
    need(arm in (("shared",) if g == 1 else ARMS))
    return f"coverage29-{block:02}-{arm}-{g}"


def schedule(g):
    return [[name(g, b, a) for b, a in trio] for trio in sequence(g)]


def permutation(n, g, block):
    need(n >= EXAMPLES and 2 <= g <= 5 and 0 <= block < BLOCKS)
    offset = 1 + int(order("shift", block, g), 16) % (n-1)
    return tuple((i + offset) % n for i in range(n))


def current(edits):
    return next((r for r in reversed(edits) if r is not None), REFERENCE)


def proposals(edits, *, training):
    """In training, begin with the reference. In assessment, begin with G1."""
    need(type(edits) is tuple and 0 < len(edits) <= (4 if training else 5))
    need(all(r is None or type(r) is p.Rule for r in edits))
    stages = (REFERENCE, *edits) if training else (edits[0] or REFERENCE, *edits[1:])
    return stages + (None,)*(5-len(stages))


def calibration(panels, fitted):
    distribution = Counter(sum(y) for _, y in panels)
    return dict(groups=len(panels), counts=[distribution[i] for i in range(9)],
                bins=[list(v) for v in fitted.bands],
                strength=p.scaled(fitted.prior.numerator, 64*fitted.prior.denominator))


@dataclass(frozen=True, slots=True)
class Episode:
    task: t.Task
    estimates: tuple
    menus: tuple
    truth: tuple

    @classmethod
    def make(cls, ref, panel, i):
        points, truth = panel
        cases, values, menus = trials.path(ref, points, truth[:4], i)
        return cls(t.Task(cases, truth[:4]), values, menus, truth)


@dataclass(frozen=True, slots=True)
class Activity:
    common: tuple
    versions: tuple
    cold: tuple
    adaptive: tuple

    def export(self):
        return [[x.export() for x in path] for path in (self.common, self.versions)] + [self.cold, self.adaptive]


def act(task, menus, edits):
    rule = current(edits)
    return Activity(t.advice(rule, menus), t.sequence(task, proposals(edits, training=True)),
                    task.forecasts(rule, adapt=False)[4:], task.forecasts(rule)[4:])


def products(pairs, letters, denom):
    """Mean product with signed target, scaled to thousandths."""
    if not pairs:
        return [0]*len(letters)
    return [p.scaled(sum(view[k]*z for view, z in pairs), len(pairs)*1000*denom) for k in letters]


class Grades:
    """Grade fixed histories with a separate outcome permutation. No re-decision on those grades."""
    def __init__(self):
        self.states = [[], []]
        self.counts = [0]*10
        self.losses = []
        self.regret = []

    def note(self, step, flags):
        trial = step.grade(flags)
        loss = trial.losses()
        chosen = step.choice
        self.counts[chosen] += 1
        self.counts[3] += loss[1] is not None
        self.counts[4] += loss[2] is not None
        delta = len(flags)*1000
        for i in (1, 2):
            if loss[i] is not None:
                if chosen == i and loss[i]-loss[0] >= delta:
                    self.counts[3+i*2] += 1
                if chosen == 0 and loss[0]-loss[i] >= delta:
                    self.counts[4+i*2] += 1
        self.counts[9] += loss[chosen] > min(z for z in loss if z is not None)
        weight = 4//len(flags)
        self.losses.append(loss[chosen]*weight)
        self.regret.append((loss[chosen]-min(z for z in loss if z is not None))*weight)
        views = trial.settle(step.memory)
        for i, view in views.items():
            self.states[i-1].append((view, (loss[0]-loss[i])*weight))
        return views

    def summary(self):
        def mean(values):
            return (sum(values)+2*len(values))//(4*len(values))
        return dict(counts=self.counts, loss=mean(self.losses), regret=mean(self.regret),
                    moments=[products(cases, p.VIEW, 4_000_000) for cases in self.states])


def grade_program(model, prepared, attempts, targets):
    """Share one real or displaced target trajectory across every option in a journal."""
    total = len(prepared)
    need(total == len(attempts) == len(targets) >= EXAMPLES and sorted(targets) == list(range(total)))
    rank, probe, costs = [], [], []
    sources, selected = (Grades(), Grades()), []
    positive = 0
    for i, (episode, action, label) in enumerate(zip(prepared, attempts, targets, strict=True)):
        truth = prepared[label].truth
        positive += sum(truth[4:])
        known = tuple(zip(episode.task.articles[:4], episode.task.support, strict=True))
        for j, case in enumerate(episode.task.articles[4:]):
            rank.append((case.signals(), 1000*truth[4+j] - action.cold[j]))
            probe.append((q.correction_inputs(model, known, case), 1000*truth[4+j] - action.adaptive[j]))
        options = [v[4:] for v in episode.estimates]+[action.cold, action.adaptive, action.versions[-1].predictions]
        costs.append([sum(q.errors(k, truth[4:])) for k in options])
        choices = []
        for k, path in enumerate((action.common, action.versions)):
            for turn, step in enumerate(path, 1):
                flags = truth[turn:turn+1] if turn < 4 else truth[4:]
                for alt, view in sources[k].note(step, flags).items():
                    priority = -model.select.score(view)
                    tie = order("example", i, k, turn, alt)
                    sample = [k, turn, step.choice, alt, [view[v] for v in p.CREDIT]]
                    choices.append((priority, tie, i, sample))
        selected.append(min(choices))
    need(len(selected) == total)
    first = sorted(selected)[:EXAMPLES]
    output = dict(groups=total, positives=positive, common=sources[0].summary(), own=sources[1].summary(),
                  losses=[(sum(c)+2*total)//(4*total) for c in zip(*costs, strict=True)],
                  rank=products(rank, p.FEATURE, 1000), probe=products(probe, p.PROBE, 1000),
                  examples=[e[3] for e in first])
    return output, [[e[2], *e[3][:2], e[3][3]] for e in first]


def message(opening, baseline, episodes, block, arm, edits):
    g = len(edits)+1
    name(g, block, arm)
    policy = current(edits)
    report, spots, trace = None, [], []
    if g > 1:
        paths = [act(e.task, e.menus, edits) for e in episodes]
        trace = [v.export() for v in paths]
        if arm != "withheld":
            remap = permutation(len(paths), g, block) if arm == "displaced" else tuple(range(len(paths)))
            report, spots = grade_program(policy, episodes, paths, remap)
    else:
        need(not episodes)
    body = dict(generation=g, reference=REFERENCE.export(), fit=baseline,
                proposals=[z.export() if z else None for z in edits], report=report)
    text = opening + "\n" + pack(body).decode("ascii")
    need(type(opening) is str and text.isascii() and 0 < len(text) <= 24_000)
    return text, dict(path=sha(pack(trace)), report=sha(pack(report)), locations=spots)
