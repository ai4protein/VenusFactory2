"""Continuous losses and review outcomes on the original four-step paths, in exact units."""
from dataclasses import dataclass

from availability import need

# A single decision's mean squared error times TURN. A four-step mean times SCALE.
TURN = 4_000_000
SCALE = 4*TURN
MARGIN = TURN//1000
NAMES = dict(common="J", common_no_credit="J_zero", common_no_outcomes="J_blind", active="E",
             frozen="F", empirical="P", no_credit="E_zero", no_outcomes="E_blind", no_adaptation="E_cold")
REFERENCES = dict(basic="basic", rich="rich", binned="binned", fixed_update="K", fitted_update="B",
                  pooled="pooled")
METRICS = ("C", "D", "A", *NAMES.values(), *REFERENCES.values(), "J_best", "J_keep", "J_prefix",
           "J_regret", "E_steps", "E_regret")
INDEX = ("journal", "block", "arm", "generation", "own", "previous")


def cost(x, truth):
    need(len(x) == len(truth) and len(x) in (1, 4))
    total = 0
    for a, b in zip(x, truth, strict=True):
        need(type(a) is int and 10 <= a <= 990 and type(b) is int and b in (0, 1))
        total += (a-1000*b)**2
    return total * (4//len(truth))


def direction(value):
    return int(value >= MARGIN)-int(value <= -MARGIN)


@dataclass(frozen=True, slots=True)
class Trial:
    choice: int
    loss: tuple

    def __post_init__(self):
        need(type(self.choice) is int and 0 <= self.choice < 3 and len(self.loss) == 3)
        need(self.loss[0] is not None and self.loss[self.choice] is not None)
        need(all(v is None or type(v) is int and 0 <= v <= TURN for v in self.loss))

    @property
    def realized(self):
        return self.loss[self.choice]

    @property
    def best(self):
        return min(x for x in self.loss if x is not None)

    @property
    def regret(self):
        return self.realized-self.best

    @property
    def gain(self):
        return self.loss[0]-self.realized

    def comparisons(self):
        return {i: self.loss[0]-x for i, x in enumerate(self.loss) if i and x is not None}


def observed(record, truth):
    selected = record[4]
    options = record[5]
    need(len(record) == 6 and len(record[1]) == len(options) == 3)
    need(all((p is None) == (q is None) for p, q in zip(record[1], options, strict=True)))
    return Trial(selected, tuple(None if q is None else cost(q, truth) for q in options))


def follow(sequence, flags, truth):
    need(len(sequence) == len(flags) == len(truth) == 4)
    return [observed(row, flags[t:t+1] if t < 4 else truth) for t, row in enumerate(sequence, 1)]


def branches(item, realized, truth):
    need(item["generation"] == 5)
    endpoint = realized[-1].realized
    evidence = []
    for i, (options, step) in enumerate(zip(item["branches"], realized, strict=True)):
        need(len(options) == 3)
        need(all(x is None or len(x[1]) == 3-i for x in options))
        losses = tuple(None if x is None else cost(x[0], truth) for x in options)
        next_trial = Trial(step.choice, losses)
        need(next_trial.realized == endpoint)
        need(step.comparisons().keys() == next_trial.comparisons().keys())
        need(i < 3 or next_trial.loss == step.loss)
        evidence.append(next_trial)
    return evidence


def common_control(path, series, known):
    """Act using the smallest error on the completed prefix, never the judged observation."""
    indices = []
    for t, row in enumerate(path, 1):
        locations = row[1]
        available = []
        for a, key in enumerate(locations):
            if key is None:
                continue
            previous = sum((series[key][i]-known[i]*1000)**2 for i in range(t))
            need(list(row[5][a]) == list(series[key][t:t+1 if t < 4 else 8]))
            available.append((previous, a))
        choice = min(available)[1]
        if t < 4:
            need(path[t][1][0] == locations[choice])
        indices.append(choice)
    return indices


def grade(item, known, truth, constants, recommended):
    scores = dict(constants)
    scores["C"] = 4*cost(item["cold"], truth)
    scores["D"] = 4*cost(item["direct"], truth)
    scores["A"] = scores["C"]-scores["D"]
    tasks = {}
    for label, code in NAMES.items():
        views = follow(item[label], known, truth)
        tasks[label] = views
        scores[code] = sum(v.realized for v in views) if code.startswith("J") else 4*views[-1].realized
    fixed = tasks["common"]
    for blind in ("common_no_credit", "common_no_outcomes"):
        need([v.loss for v in tasks[blind]] == [v.loss for v in fixed])
    scores.update(J_best=sum(v.best for v in fixed), J_keep=sum(v.loss[0] for v in fixed),
                  J_prefix=sum(v.loss[k] for v, k in zip(fixed, recommended, strict=True)),
                  J_regret=sum(v.regret for v in fixed), E_steps=sum(v.realized for v in tasks["active"]),
                  E_regret=sum(v.regret for v in tasks["active"]))
    need(scores["J"]-scores["J_best"] == scores["J_regret"])
    if item["generation"] == 1:
        need(scores["E"] == scores["F"] == scores["P"] == scores["D"])
        need(scores["E_cold"] == scores["C"])
    need(set(scores) == set(METRICS) and all(type(z) is int and -SCALE <= z <= SCALE for z in scores.values()))
    if item["generation"] == 5:
        tasks["terminal"] = branches(item, tasks["active"], truth)
    return scores, tasks


def cells(facts, source, truth, series):
    known = source["known"]
    reference = facts["reference"]
    need(set(reference) == set(REFERENCES))
    constants = {key: 4*cost(reference[name], truth) for name, key in REFERENCES.items()}
    origin = facts["results"][0]["common"]
    chosen = common_control(origin, series, known)
    shared = {}
    for record in facts["results"]:
        need(all(a[0] == b[0] and a[1] == b[1] and a[5] == b[5]
                 for a, b in zip(origin, record["common"], strict=True)))
        outcomes, paths = grade(record, known, truth, constants, chosen)
        block = record["block"]
        if record["generation"] == 1:
            need(shared.setdefault(block, outcomes) == outcomes)
        prefix = (facts["index"], block, record["arm"], record["generation"],
                  int(source["own"]), int(source["previous"]))
        yield (*prefix, *(outcomes[k] for k in METRICS)), paths
