"""Second implementation of the decision algebra on vectors of integer millionths.

Use scaled rational units throughout and pool journal contributions by
reducing a list of histories. No imports from the primary decision code.
"""

from collections import defaultdict
from fractions import Fraction as F
from functools import lru_cache
from math import fsum
from pathlib import Path
import sys

from eval_alt_ranks import REFERENCES, U, require, sha

PRIOR = Path(__file__).resolve().parent.parent / "linkage-scale"
if str(PRIOR) not in sys.path:
    sys.path.insert(0, str(PRIOR))
import scale_recount as scalar  # noqa: E402

ORIGINAL = dict(
    partition="d",
    credit="y",
    weight=1,
    choose=["add", "d", ["mul", 0.5, ["mul", "m", "n"]]],
    approve="d",
)
COLUMNS = "adswfroqb"
OFFSETS = ((7, 4), (6, 4), (5, 7))


def formula(node, depth=1):
    """Translate only supported JSON data into rational operations. No source execution."""
    require(depth <= 8, "depth")
    if type(node) is str:
        require(len(node) == 1 and node in COLUMNS + "mnhkyzuvjt", "field")
        return lambda values: values[node]
    if type(node) in (float, int):
        amount = F(str(node)) * U
        require(amount.denominator == 1 and abs(amount) <= 8 * U, "constant")
        fixed = int(amount)
        return lambda _: fixed
    require(type(node) is list and node, "operation")
    op = node[0]
    arity = 3 if op == "ifpos" else 1 if op == "abs" else 2
    require(len(node) == arity + 1, "arity")
    args = [formula(n, depth + 1) for n in node[1:]]
    if op == "abs":
        return lambda v: abs(args[0](v))
    if op == "ifpos":
        return lambda v: args[1 if args[0](v) > 0 else 2](v)

    def ratio(x, y):
        return 0 if abs(y) < 1 else F(x * U, y)

    binary = dict(
        add=lambda x, y: x + y,
        sub=lambda x, y: x - y,
        mul=lambda x, y: F(x * y, U),
        div=ratio,
        min=min,
        max=max,
    )[op]

    def operation(v):
        result = binary(args[0](v), args[1](v))
        return min(32 * U, max(-32 * U, result))

    return operation


def compile_tree(tree):
    root = formula(tree)
    return lambda inputs: max(-U, min(U, round(root(inputs))))


def mean(seq):
    return round(F(sum(seq), len(seq)))


def indices(order):
    return "".join(str(k) for k in order)


def winner(scores):
    return max(range(len(scores)), key=scores.__getitem__)


def alternate():
    return [
        (start, (start + a) % 8, (start + b) % 8)
        for band in range(4)
        for idx, (a, b) in enumerate(OFFSETS)
        for start in range(8)
        if (idx + start) % 4 == band
    ]


def menu(earlier, later, unseen=False):
    result = []
    for i, o, k in alternate() if unseen else scalar.TRIPLES:
        ids = (o, k, i) if sum(earlier[i]) < sum(earlier[o]) else (i, k)
        fields = [scalar.view(ids, side, earlier, later) for side in range(1, len(ids))]
        result.append((ids, fields))
    return result


def next_ids(index):
    return {k: index[(i + 1) % len(index)] for i, k in enumerate(index)}


def codes(questions):
    return [indices(opts) for opts, _ in questions]


def baseline(data, batches):
    """Fit the mean and paired comparators and form the ridge normal equations."""
    vectors = []
    means = defaultdict(list)
    pairs = defaultdict(list)
    for batch in batches:
        for j in batch:
            first, second, _, last = data[j]
            rewards = list(map(mean, last))
            local = defaultdict(list)
            for ids, info in menu(first, second):
                means[ids[1]].append(rewards[ids[1]])
                for side, values in enumerate(info, 1):
                    u, v = ids[0], ids[side]
                    change = rewards[v] - rewards[u]
                    local[u, v].append(change)
                    vectors.append((scalar.row(ids, side, values), change / U, 1 / len(info)))
            for pair, vals in local.items():
                pairs[pair].append(mean(vals))
    return (
        [mean(means[i]) for i in range(8)],
        {k: mean(v) for k, v in pairs.items()},
        scalar.ridge(vectors),
    )


def conventional(questions, fit, root):
    priors, paired, beta = fit
    columns = [[] for _ in range(7)]
    for opts, info in questions:
        lines = [[0] * 7]
        for side, values in enumerate(info, 1):
            a, d, s = values[:3]
            x = scalar.row(opts, side, values)
            linear = round(U * fsum(c * b for c, b in zip(x, beta, strict=True)))
            old, new = opts[0], opts[side]
            lines.append(
                [
                    d,
                    d - s,
                    a + d,
                    priors[new] - priors[old],
                    paired.get((old, new), 0),
                    linear,
                    d if side == 1 else -2 * U,
                ]
            )
        for out, row in zip(columns, zip(*lines, strict=True), strict=True):
            out.append(winner(row))
    values = [root, *(indices(col) for col in columns), "0" * 24, "1" * 24]
    return dict(zip((*REFERENCES, "keep", "install"), values, strict=True))


def agenda(data, batches):
    training = []
    for stage in batches:
        other = next_ids(stage)
        situations = []
        for j in stage:
            origin, audit, _, truth = data[j]
            natural = list(map(mean, truth))
            displaced = list(map(mean, data[other[j]][3]))
            for slot, (ids, info) in enumerate(menu(origin, audit)):
                primary = tuple(natural[k] for k in ids)
                unrelated = tuple(displaced[k] for k in ids)
                situations.append((j, slot, ids, info, primary, unrelated))
        training.append(situations)
    return training


def moments(journals):
    combined = defaultdict(list)
    for item in journals:
        for key, group in item.items():
            amount, mass = map(sum, zip(*group, strict=True))
            combined[key].append((F(amount, len(group)), F(mass, len(group))))
    state = {}
    for key, pairs in combined.items():
        amount, mass = map(sum, zip(*pairs, strict=True))
        if mass:
            state[key] = (round(amount / mass), round(U * mass / (4 * U + mass)))
    return state


class Revision:
    def __init__(self, p):
        self.partition = compile_tree(p["partition"])
        self.credit = compile_tree(p["credit"])
        self.weight = compile_tree(p["weight"])
        self.choose = compile_tree(p["choose"])

    def choose_row(self, state, opts, info):
        rivals = []
        scores = [0]
        for side, fields in enumerate(info, 1):
            v = dict(zip(COLUMNS, fields, strict=True))
            mapped = round(F(self.partition(v), U // 4))
            labels = ((opts[0], opts[side]), ("role", side, mapped))
            for key, (x, y) in zip(labels, ("mn", "hk"), strict=True):
                v[x], v[y] = state.get(key, (0, 0))
            scores.append(self.choose(v))
            rivals.append((labels, v))
        return winner(scores), scores, rivals

    def experience(self, schedule, channel="aligned", omit=None, match=None):
        require(not (omit is not None and match is not None), "omission type")
        histories = []
        state = {}
        excluded = []
        if channel == "empty":
            return state, excluded
        for t, entries in enumerate(schedule):
            choices = [self.choose_row(state, q, a) for j, k, q, a, *other in entries]
            y = [entry[5 if channel == "rotated" else 4] for entry in entries]
            skipped = set()
            if omit is not None:
                skipped = {
                    i
                    for i, ((k, _, _), pay) in enumerate(zip(choices, y, strict=True))
                    if k == omit and max(pay) - pay[k] >= 5000
                }
            if match is not None:
                ordered = sorted(
                    range(len(entries)),
                    key=lambda i: sha(["journal-transfer", "omission", t, *entries[i][:2]]),
                )
                skipped = set(ordered[: len(match[t])])
            excluded.append(sorted(skipped))
            group = defaultdict(lambda: defaultdict(list))
            for i, ((chosen, estimates, info), pay) in enumerate(zip(choices, y, strict=True)):
                if i in skipped:
                    continue
                for side, (tags, v) in enumerate(info, 1):
                    v.update(
                        y=pay[side] - pay[0],
                        z=estimates[side],
                        u=U * int(chosen == side),
                        v=U * int(pay[side] == max(pay)),
                        j=max(pay) - pay[chosen],
                        t=pay[chosen] - pay[0],
                    )
                    weight = max(0, self.weight(v))
                    value = weight * self.credit(v)
                    for key in tags:
                        group[entries[i][0]][key].append((value, weight))
            histories.extend(group.values())
            state = moments(histories)
        return state, excluded

    def predict(self, state, exam):
        actions = []
        scores = []
        for opts, info in exam:
            chosen, values, _ = self.choose_row(state, opts, info)
            actions.append(chosen)
            scores.append(values[1:])
        return indices(actions), scores


def judge(expression, exam):
    pick = []
    ratings = []
    for _, views in exam:
        values = [expression(dict(zip(COLUMNS, v, strict=True))) for v in views]
        pick.append(winner([0, *values]))
        ratings.append(values)
    return indices(pick), ratings


def anchoring(options, selected, values):
    order = [opts[int(code)] for (opts, _), code in zip(options, selected, strict=True)]
    return [mean([values[k] for k in order[i : i + 6]]) for i in range(0, 24, 6)]


class Reference:
    def __init__(self, packet, batches, targets):
        self.ids = tuple(targets)
        self.extra = dict(packet["last"] or [])
        self.data = {j: normal for j, normal, _ in packet["observations"]}
        reverse = {j: alternate for j, _, alternate in packet["observations"]}
        require(all(len(self.data[j]) == len(reverse[j]) == 3 for j in targets), "hidden units")
        self.adaptation = agenda(self.data, batches)
        self.backward = agenda(reverse, batches)
        fit = baseline(self.data, batches)
        self.mapping = next_ids(self.ids)
        self.views = {}
        self.menus = {}
        root = Revision(ORIGINAL)
        state = root.experience(self.adaptation)[0]
        for j in self.ids:
            a, b, c = self.data[j]
            direct = menu(a, b)
            selection = conventional(direct, fit, root.predict(state, direct)[0])
            other = self.data[self.mapping[j]][1]
            origin, audit = (
                [anchoring(direct, selection[rule], anchor) for rule in REFERENCES]
                for anchor in [list(col) for col in zip(*c, strict=True)][:2]
            )
            self.views[j] = dict(
                primary=direct,
                other=menu(a, other),
                reused=menu(a, a),
                recent=menu(a, c),
                held=menu(a, b, True),
                reverse=menu(*reverse[j][:2]),
                approval=menu(origin, audit, True),
                stale_gate=menu(origin, origin, True),
            )
            self.menus[j] = dict(
                unit=j,
                selectors=selection,
                **{k: codes(self.views[j][k]) for k in ("primary", "held", "reverse", "approval")},
            )
        self.memo = lru_cache(maxsize=36)(self._series)

    def _series(self, key):
        import json

        p = json.loads(key)
        model = Revision(p)
        aligned = model.experience(self.adaptation)[0]
        rotated = model.experience(self.adaptation, "rotated")[0]
        backward = model.experience(self.backward)[0]
        gate = compile_tree(p["approve"])
        output = {}
        for j in self.ids:
            conditions = self.views[j]
            action, rating = model.predict(aligned, conditions["primary"])
            consent, rules = judge(gate, conditions["approval"])
            history = dict(
                adapted=action,
                cold=model.predict({}, conditions["primary"])[0],
                rotated=model.predict(rotated, conditions["primary"])[0],
                approval=consent,
                stale_gate=judge(gate, conditions["stale_gate"])[0],
                reverse=model.predict(backward, conditions["reverse"])[0],
            )
            history.update(
                {
                    k: model.predict(aligned, conditions[k])[0]
                    for k in ("reused", "other", "recent", "held")
                }
            )
            anchors = list(zip(*self.data[j][2], strict=True))
            if self.extra:
                anchors.append(self.extra[j])
            sheet = [anchoring(conditions["primary"], action, anchor) for anchor in anchors]
            output[j] = (history, dict(adapted=rating, approval=rules), sheet)
        return output

    def series(self, program):
        from eval_alt_ranks import raw

        return self.memo(raw(program))
