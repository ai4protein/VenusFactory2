"""Exact, independent audit of final-group scores for numerical operator programs.

evaluate() takes the three trees directly. checkpoints() and crosses() optionally
consume an already verified report in memory. Running this file tests synthetic
examples and the starting rule against the pre-existing static development table.
No writer, receipt, generated file or model is accessed by the command.
"""

from fractions import Fraction as F
from functools import lru_cache
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
import refit


MODELS = ("adjusted", "title")
CONDITIONS = ("full", "empty", "self", "next", "previous")
START = dict(update="step", entry="u", keep="u")
MICRO = 1_000_000
ZERO = F()


def require(test, message):
    if not test:
        raise ValueError(message)


def average(items):
    rows = tuple(items)
    return sum(rows, ZERO) / len(rows)


def clamp(x, limit):
    return max(F(-limit), min(F(limit), x))


def expression(tree, env):
    """Total scalar interpreter. Validate both sides even on inactive branches."""
    remaining = 48

    def compute(t, level):
        nonlocal remaining
        remaining -= 1
        require(remaining >= 0 and level <= 8, "tree limits")
        if type(t) is str:
            require(t in env, "unknown input")
            return env[t]
        if type(t) in (int, float):
            require(-8 <= t <= 8, "constant bounds")
            value = F(str(t))
            require(MICRO % value.denominator == 0, "constant precision")
            return value
        require(type(t) is list and t and type(t[0]) is str, "invalid expression")
        op = t[0]
        require(len(t) == {"ifpos": 4, "abs": 2}.get(op, 3), "arity")
        values = [compute(v, level + 1) for v in t[1:]]
        if op == "ifpos":
            return values[1] if values[0] > 0 else values[2]
        if op == "abs":
            return abs(values[0])
        x, y = values
        if op == "add":
            result = x + y
        elif op == "sub":
            result = x - y
        elif op == "mul":
            result = x * y
        elif op == "div":
            result = ZERO if abs(y) < F(1, MICRO) else x / y
        elif op == "min":
            result = min(x, y)
        elif op == "max":
            result = max(x, y)
        else:
            raise ValueError("unknown operator")
        return clamp(result, 32)

    return compute(tree, 1)


def source(journals, w, condition):
    """Keep recipients fixed and move source F only. A journal has one vote."""
    require(condition in CONDITIONS and len(journals) == 3, "condition or source")
    shifts = {"self": 0, "next": 1, "previous": 2}
    if condition == "empty":
        light = step = strong = w
        separate = [w] * 3
    else:
        moments = []
        for i, recipient in enumerate(journals):
            if condition == "full":
                pairs = [(r.inputs, r.tests) for r in recipient]
            else:
                donor = journals[(i + shifts[condition]) % 3]
                pairs = [(d.inputs, r.tests) for r in recipient for d in donor]
            moments.append(refit.moments(pairs))
        joint = tuple(average(row) for row in zip(*moments, strict=True))
        light, step, strong = (refit.solve(joint, F(1, d), w) for d in (1000, 100, 10))
        separate = [refit.solve(m, F(1, 100), w) for m in moments]
    out = []
    for j, current in enumerate(w):
        low, mid, high = sorted(F(a[j] - current, MICRO) for a in separate)
        out.append(dict(axis=F(j), w=F(current, MICRO),
                        light=F(light[j] - current, MICRO), step=F(step[j] - current, MICRO),
                        strong=F(strong[j] - current, MICRO), low=low, high=high,
                        mean=(low + mid + high) / 3, spread=high - low))
    return tuple(out)


def revise(expr, inputs):
    def coordinate(env):
        change = round(MICRO * expression(expr, env))
        return min(MICRO, max(-MICRO, int(MICRO * env["w"]) + change))
    return tuple(coordinate(env) for env in inputs)


def score(w, journal):
    """Original minus corrected loss in bp. First two entries are half gains."""
    totals = [0] * 6
    for block in journal:
        correction = [round(clamp(sum((x * y for x, y in zip(f, w, strict=True)), ZERO)
                                  / MICRO, 1) * 10_000) for f in block.inputs]
        for h, period in enumerate(block.tests):
            num = sum((10_000 * a - b * z) * z
                      for (a, b), z in zip(period, correction, strict=True))
            units = (abs(num) + 50_000_000) // 100_000_000
            totals[h] += -units if num < 0 else units
    a, b, c, d, e, f = (F(value, 200_000 * len(journal)) for value in totals)
    return a, b, c + d, e + f


@lru_cache(maxsize=1)
def banks():
    data = refit.load()
    reference, groups = refit.allocate()
    require(len(groups) == 50, "group count")
    result = {}
    for model in MODELS:
        journals = refit.journals(data, model)
        ref = refit.solve(refit.aggregate(journals, reference), F(1, 1000), refit.ZERO)
        result[model] = []
        for src, targets in groups[40:50]:
            require(len(targets) == 3 and len(set(src + targets)) == 6, "journal assignment")
            rows = tuple((journals[i], score(ref, journals[i])) for i in targets)
            result[model].append((ref, tuple(journals[i] for i in src), rows))
    return result


@lru_cache(maxsize=10)
def panel(model, condition):
    return tuple((source(src, ref, condition), rows) for ref, src, rows in banks()[model])


def cast(tree, u, d, past):
    n = len(past)
    scale = (abs(u) + d + sum(abs(z) for z, _ in past)) / (n + 1) or F(1)
    values = [(clamp(z / scale, 8), vote) for z, vote in past]
    denom = n or 1
    env = dict(u=clamp(u / scale, 8), d=clamp(d / scale, 8), n=F(min(32, n)),
               avg=sum((z for z, _ in values), ZERO) / denom,
               mag=sum((abs(z) for z, _ in values), ZERO) / denom,
               under=sum((z for z, yes in values if not yes and z > 0), ZERO) / denom,
               over=sum((-z for z, yes in values if yes and z < 0), ZERO) / denom,
               rate=F(sum(yes for _, yes in values), denom),
               last=values[-1][0] if values else ZERO)
    return expression(tree, env) > 0


def run(program, groups):
    """Evaluate one model, one assignment and one checkpoint from empty history."""
    history = []
    total = dict(forced=ZERO, audit=ZERO, gain=ZERO)
    for features, targets in groups:
        proposal = revise(program["update"], features)
        pending = []
        for journal, before in targets:
            after = score(proposal, journal)
            x, y, b, c = (new - old for new, old in zip(after, before, strict=True))
            early, d = x + y > 0, abs(x - y) / 2
            matched = [h for h in history if h[0] == early]
            entry = [((trial + held * final) / 2, voted)
                     for _, voted, held, trial, final in matched]
            keep = [(final, held) for _, _, held, trial, final in matched
                    if (trial > 0) == (b > 0)]
            admit = cast(program["entry"], (x + y) / 2, d, entry)
            retain = cast(program["keep"], (x + y + b) / 3, d, keep)
            pending.append((early, admit, retain, b, c))
            total["forced"] += after[3]
            total["audit"] += c
            total["gain"] += admit * (b + retain * c) / 2
        history.extend(pending)
    require(len(history) == 30, "expected 30 target journals")
    return {field: value / 30 for field, value in total.items()}


@lru_cache(maxsize=1024)
def _evaluate(encoded, condition):
    program = json.loads(encoded)
    return {model: run(program, panel(model, condition)) for model in MODELS}


def evaluate(program, condition="full"):
    """Return fresh nested dictionaries of exact Fraction means for both models."""
    require(type(program) is dict and set(program) == set(START), "program")
    require(condition in CONDITIONS, "assignment")
    encoded = json.dumps(program, sort_keys=True, allow_nan=False)
    cache = _evaluate(encoded, condition)
    return {model: dict(values) for model, values in cache.items()}


def all_conditions(program):
    return {k: evaluate(program, k) for k in CONDITIONS}


def checkpoints(report):
    """[path][generation-1][submitted|installed][condition][model][metric]."""
    out = {}
    for name, path in report["paths"].items():
        incumbent = START
        out[name] = []
        for row in path:
            submitted = report["slots"][row["slot"]]["program"]
            if submitted is None:
                submitted = incumbent
            incumbent = row["installed"]
            out[name].append(dict(submitted=all_conditions(submitted),
                                  installed=all_conditions(incumbent)))
    return out


def crosses(report):
    """[linked path][update generation][gate generation][condition][model][metric]."""
    results = {}
    for name in ("0-linked", "1-linked", "2-linked"):
        path = report["paths"][name]
        rules = {0: START, **{g: path[g - 1]["installed"] for g in (1, 3, 5)}}
        results[name] = {
            i: {j: all_conditions(dict(gate, update=update["update"]))
                for j, gate in rules.items()} for i, update in rules.items()}
    return results


def self_test():
    from unittest.mock import patch

    # The source-free intervention erases steps without erasing w or axis.
    w = (250_000, -500_000, 0)
    empty = source(((), (), ()), w, "empty")
    require(revise("step", empty) == w, "empty source")
    require(revise(["ifpos", "axis", 0, "w"], empty) == (500_000, -500_000, 0),
            "empty source retains non-source inputs")
    require(expression(["div", -1, 0.000001], {}) == -32, "division boundary")
    require(revise(["div", 0.000005, 2], empty) == (250_002, -499_998, 2), "rounding")
    # Identical target gains +1 bp. Entry only when there are no past matches.
    feature = (F(1), ZERO, ZERO)
    period = ((100000, 0), (0, 0), (0, 0))
    block = refit.Block((feature,) * 3, (period,) * 6)
    baseline = score(w, (block,))
    groups = [(empty, (((block,), baseline),) * 3)] * 10
    synthetic = dict(update=1, entry=["sub", 1, "n"], keep=1)
    actual = run(synthetic, groups)
    require(actual == dict(forced=F(1), audit=F(3, 4), gain=F(3, 40)), "synchronous")
    require(run(dict(synthetic, entry=1, keep=0), groups)["gain"] == F(3, 8), "withdrawal")
    require(run(dict(synthetic, entry=0), groups)["gain"] == ZERO, "refusal")
    # Trial loses one bp and audit gains two. Refused offers with forced retention
    # provide positive entry targets. With forced withdrawal they do not.
    zero_source = source(((), (), ()), refit.ZERO, "empty")
    negative = ((-100000, 0), (0, 0), (0, 0))
    double = ((200000, 0), (0, 0), (0, 0))
    shifted = refit.Block((feature,) * 3, (period, period, negative, negative, double, double))
    waves = [(zero_source, (((shifted,), (ZERO,) * 4),) * 3)] * 10
    learned = dict(update=1, entry="under", keep=1)
    require(run(learned, waves)["gain"] == F(9, 20), "foregone continuation")
    require(run(dict(learned, keep=0), waves)["gain"] == ZERO, "foregone withdrawal")
    require(run(learned, waves)["gain"] == F(9, 20), "independent histories")
    # A missing submission retains the preceding checkpoint, including its gate.
    # Use the empty intervention to hand-check selected crossed programs.
    one = dict(update=1, entry=1, keep=1)
    two = dict(update=-1, entry=0, keep=1)
    mock = dict(paths={f"{i}-linked": [dict(slot=str(g), installed=p)
                                      for g, p in enumerate((one, one, two, two, two))]
                       for i in range(3)},
                slots={str(g): dict(program=p) for g, p in enumerate((one, None, two, two, two))})
    _evaluate.cache_clear()
    try:
        with patch.dict(globals(), {"panel": lambda model, condition: waves}):
            stages, swaps = checkpoints(mock), crosses(mock)
    finally:
        _evaluate.cache_clear()
    require(stages["0-linked"][1]["submitted"] == stages["0-linked"][0]["installed"],
            "failed submission carries parent")
    for model in MODELS:
        a = swaps["1-linked"][1][1]["empty"][model]
        b = swaps["1-linked"][1][3]["empty"][model]
        require(a["forced"] == b["forced"] and a["audit"] == b["audit"] and
                b["gain"] == ZERO, "crossed programs")
    # Cross-check the original gate under all five source assignments.
    archive = json.loads((refit.HERE / "refits.json").read_bytes())
    names = dict(full="main", empty="unchanged", self="source_self",
                 next="source_next", previous="source_previous")
    for condition, arm in names.items():
        actual = evaluate(START, condition)
        for model in MODELS:
            groups = archive["models"][model]["groups"][40:50]
            decisions = [row for g in groups for row in g["arms"][arm]["decisions"]]
            expected = dict(forced=average(F(row["proposed"][2]) for row in decisions),
                            audit=average(F(row["c"]) for row in decisions),
                            gain=average(F(row["gain"]) for row in decisions))
            require(expected == actual[model], f"static reference {model} {arm}")
            for (env, targets), group in zip(panel(model, condition), groups, strict=True):
                weights = revise("step", env)
                require(list(weights) == group["arms"][arm]["weights"], "weights")
                for (journal, before), row in zip(targets, group["arms"][arm]["decisions"],
                                                  strict=True):
                    after = score(weights, journal)
                    x, y, b, c = [u - v for u, v in zip(after, before, strict=True)]
                    require([str(x + y), str(b), str(c)] == [row[k] for k in "abc"],
                            "per-journal signals")
    print("Passed synthetic tests and 300 journal comparisons across 5 source assignments.")


if __name__ == "__main__":
    self_test()
