"""Independent recomputation of the frozen curves, using only in-memory panels."""

from collections import Counter, namedtuple
from functools import cache
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
from random import Random


def _interpreter():
    file = Path(__file__).with_name("independent.py")
    spec = spec_from_file_location("_return_reference", file)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.independent


independent = _interpreter()
_ARMS = ("paired", "permuted", "unaided")
_MODES = ("recent", "shrink", "own")
_Row = namedtuple("_Row", "warm cold predictions counts")


def _require(ok, location):
    if not ok:
        raise ValueError(f"Curve mismatch at {location}")


def _match(actual, expected, path):
    _require(type(actual) is type(expected), path)
    if isinstance(expected, dict):
        _require(actual.keys() == expected.keys(), path + " keys")
        for key in expected:
            _match(actual[key], expected[key], f"{path}/{key}")
    elif isinstance(expected, list):
        _require(len(actual) == len(expected), path + " length")
        for i, item in enumerate(expected):
            _match(actual[i], item, f"{path}/{i}")
    else:
        _require(actual == expected, path)


def _units(total, groups):
    # One group scores six journals of three papers each on a 1/1320 grid.
    return round(total * 1000 / (18 * 1320**2 * groups), 9)


def _inference(n):
    rng = Random(260414)
    samples = [tuple(rng.randrange(n) for _ in range(n)) for _ in range(20000)]

    @cache
    def limits(totals):
        if len(set(totals)) == 1:
            return [sum(totals)] * 2
        trials = sorted(sum(map(totals.__getitem__, sample)) for sample in samples)
        return [trials[500], trials[19499]]

    def summarize(lines, repeat=1):
        totals = tuple(map(sum, zip(*lines, strict=True)))
        _require(len(lines) == 3 and len(totals) == n, "paired sample")
        denominator = 3 * n * repeat
        full = sum(totals)
        deleted = [full - value for value in totals]
        return dict(gain=_units(full, denominator),
                    interval=[_units(x, denominator) for x in limits(totals)],
                    drop=[_units(x, denominator - 3 * repeat)
                          for x in (min(deleted), max(deleted))],
                    writers=[_units(sum(line), n * repeat) for line in lines],
                    affected=sum(x != 0 for x in totals),
                    sums=list(totals), repeat=repeat)

    return summarize


def _gap(old, other, final):
    return 3 * (other - old) * (other + old - 80 * final)


def _simple(block, mode):
    # For squared loss the closest prediction to a sample mean wins.
    def pair(x, y, t, z):
        old = 24 * (1 + x)
        recent = 24 * (1 + y)
        shrink = 12 * (2 + x + y)
        offer = recent if mode == "recent" else shrink
        selected = min((15 * (1 + x + y), offer), key=lambda p: abs(p - 40 * t))
        return old, selected, _gap(old, selected, t) > 0

    bins = {True: [], False: []}
    for row in block[:6]:
        old, selected, screen = pair(*row)
        bins[screen].append((row[3], _gap(old, selected, row[3])))
    costs = Counter()
    for row in block[6:]:
        x, y, t, z = row
        old, selected, screen = pair(*row)
        history = bins[screen]
        mean = sum(delta for _, delta in history) > 0
        ticks = 40 * (t + sum(value for value, _ in history))
        weight = len(history) + 1
        smooth = abs(weight * old - ticks) < abs(weight * selected - ticks)
        choices = dict(always=old, never=selected, screen=old if screen else selected,
                       mean=old if mean else selected, smooth=old if smooth else selected)
        forecasts = {key: p * 11 for key, p in choices.items()}
        forecasts["pooled"] = (x + y + t + 1) * 120
        for key, p in forecasts.items():
            costs[key] += z * (1320 - p)**2 + (3 - z) * p**2
    return costs


def _programs(records):
    """Rebuild program histories from choices, including failed slots."""
    def key(item):
        _require(set(item) == {"offer", "restore"}, "program")
        return json.dumps(item, sort_keys=True, separators=(",", ":"))

    tracks, options = {}, []
    for record in records:
        ident = record["arm"], record["line"]
        _require(type(record["line"]) is int and ident not in tracks
                 and len(record["updates"]) == 4, ident)
        stack = [key(record["start"])]
        tracks[ident] = [stack[0]]
        steps = []
        for update in record["updates"]:
            choice = update["choice"]
            possible = {"hold": stack[-1]}
            if len(stack) > 1:
                possible["return"] = stack[-2]
            if update["submitted"] is not None:
                possible["adopt"] = key(update["submitted"])
            _require((choice == "failed") == ("adopt" not in possible), ident)
            _require(choice == "failed" or choice in possible, ident)
            if choice == "return":
                stack.pop()
            elif choice == "adopt":
                stack.append(possible["adopt"])
            _require(key(update["active"]) == stack[-1], (ident, "active"))
            _require(update.get("depth", len(stack)) == len(stack), (ident, "depth"))
            tracks[ident].append(stack[-1])
            steps.append((choice, possible["hold"], stack[-1], set(possible.values())))
        options.append((ident, steps))
    _require(set(tracks) == {(a, i) for a in _ARMS for i in range(3)}, "lineages")
    for i in range(3):
        _require(len({tracks[a, i][0] for a in _ARMS}) == 1, "shared start")
    return tracks, options


def _panel(program, mode, block):
    support, targets = block[:6], block[6:]
    votes = independent(program, support, targets, fixed=mode)
    cold = independent(program, [], targets, fixed=mode)
    counts = Counter(decisions=len(targets))
    for row, vote, base in zip(targets, votes, cold, strict=True):
        delta = _gap(vote["r"], vote["b"], row[3])
        old = vote["restore"]
        correct = (delta > 0) == old
        action = "restore" if old else "hold"
        outcome = "neutral" if delta == 0 else ("right" if correct else "error")
        counts[action + "_" + outcome] += 1
        different = vote["r"] != vote["b"]
        counts["opportunity"] += different
        counts["matched_history"] += vote["n"] > 0
        counts["changed"] += vote["prediction"] != base["prediction"]
        for kind in ("wrong", "miss"):
            if vote[kind]:
                counts[kind + "_exposed"] += 1
                counts[kind + "_usable"] += different
    return _Row(121 * sum(v["loss"] for v in votes),
                121 * sum(v["loss"] for v in cold),
                tuple(v["prediction"] for v in votes), counts)


def _orders():
    generator = Random(261931)
    for _ in range(32):
        indices = list(range(6))
        generator.shuffle(indices)
        yield indices


def _shuffle(program, block, observed):
    # Score identical permutations only once, retaining their multiplicities.
    alternatives = Counter(tuple(block[i][3] for i in order) for order in _orders())
    total, flips, affected = 0, 0, set()
    for outcomes, repeat in alternatives.items():
        history = [(*row[:3], z) for row, z in zip(block[:6], outcomes, strict=True)]
        votes = independent(program, history, block[6:], fixed="recent")
        total += repeat * (121 * sum(v["loss"] for v in votes) - observed.warm)
        for j, vote in enumerate(votes):
            if vote["prediction"] != observed.predictions[j]:
                affected.add(j)
                flips += repeat
    return total, flips, len(affected)


def _subtract(left, right):
    return tuple(tuple(x - y for x, y in zip(a, b, strict=True))
                 for a, b in zip(left, right, strict=True))


def _mode(mode, tracks, groups, panel, estimate):
    n = len(groups)
    profiles = {arm: [] for arm in _ARMS}
    warm, cold, behavior = {}, {}, {}
    for arm in _ARMS:
        for g in range(5):
            panels = [[panel(tracks[arm, i][g], mode, group) for group in groups]
                      for i in range(3)]
            if g == 4:
                behavior[arm] = panels
            counts = Counter()
            for writer in panels:
                for row in writer:
                    counts.update(row.counts)
            warm[arm, g] = tuple(tuple(v.warm for v in w) for w in panels)
            cold[arm, g] = tuple(tuple(v.cold for v in w) for w in panels)
            profiles[arm].append(dict(
                warm=_units(sum(map(sum, warm[arm, g])), 3 * n),
                cold=_units(sum(map(sum, cold[arm, g])), 3 * n),
                counts=dict(+counts)))

    a = "paired"
    final = warm[a, 4]
    diag = {"cold_gain": estimate(_subtract(cold[a, 0], cold[a, 4]))}
    comparisons = {"from_start": estimate(_subtract(warm[a, 0], final))}
    differences = {}
    for other in _ARMS[1:]:
        comparisons["warm_" + other] = estimate(_subtract(warm[other, 4], final))
        differences[other] = sum(
            x != y for i in range(3) for j in range(n)
            for x, y in zip(behavior[a][i][j].predictions,
                            behavior[other][i][j].predictions, strict=True))

    if mode != "own":
        benefit = {k: _subtract(cold[k], warm[k]) for k in warm}
        comparisons["calibration"] = estimate(benefit[a, 4])
        for g in (0, 2):
            comparisons[f"learning_since_{g}"] = estimate(_subtract(benefit[a, 4], benefit[a, g]))
        for other in _ARMS[1:]:
            comparisons["learning_" + other] = estimate(_subtract(benefit[a, 4], benefit[other, 4]))
        for g in range(1, 5):
            comparisons[f"step_{g}"] = estimate(_subtract(warm[a, g-1], warm[a, g]))
        simple = [_simple(block, mode) for block in groups]
        diag["baselines"] = {}
        for key in simple[0]:
            line = tuple(v[key] for v in simple)
            diag["baselines"][key] = _units(sum(line), n)
            comparisons["versus_" + key] = estimate(_subtract((line,) * 3, final))

    if mode == "recent":
        changed = affected = 0
        perturbed, known = [], {}
        for i in range(3):
            line = []
            program = json.loads(tracks[a, i][4])
            for j, group in enumerate(groups):
                key = json.dumps(program["restore"]), group
                if key not in known:
                    known[key] = _shuffle(program, group, behavior[a][i][j])
                cost, flips, targets = known[key]
                changed += flips
                affected += targets
                line.append(cost)
            perturbed.append(line)
        comparisons["content"] = estimate(perturbed, 32)
        diag["shuffled"] = dict(predictions_changed=changed, targets_by_writer=affected)
    passed = min(q["interval"][0] for q in comparisons.values()) > 0 and min(differences.values()) > 0
    return dict(profiles=profiles, contrasts=comparisons, diagnostics=diag,
                forecast_disagreements=differences, passed=passed)


def _approvals(options, groups, panel):
    @cache
    def loss(rule):
        return sum(panel(rule, mode, group).warm for mode in ("own", "recent") for group in groups)

    approvals = []
    for (arm, line), steps in options:
        actions = []
        for choice, before, after, alternatives in steps:
            # A failed submission holds. The diagnostic comparator still
            # includes the predecessor if one had been on the stack.
            gain = loss(before) - loss(after)
            regret = loss(after) - min(map(loss, alternatives))
            actions.append(dict(choice=choice, gain=_units(gain, 2 * len(groups)),
                                regret=_units(regret, 2 * len(groups))))
        approvals.append(dict(arm=arm, line=line, actions=actions))
    return approvals


def check_curves(programs, held, answers):
    """Check both raw endpoint results of scoring.evaluate or raise ValueError.

    Program selection on development journals is taken as given. All held
    losses, decisions, paired estimates and gates are recomputed here.
    """
    try:
        _require(set(held) == set(answers) == {"title", "access"}, "endpoints")
        n = len(held["title"])
        _require(20 <= n <= 64 and len(held["access"]) == n, "group counts")
        tracks, options = _programs(programs)
        estimate = _inference(n)

        @cache
        def decode(rule):
            return json.loads(rule)

        @cache
        def score(offer, restore, mode, block):
            return _panel(dict(offer=decode(offer), restore=decode(restore)), mode, block)

        @cache
        def expressions(rule, mode):
            parsed = decode(rule)
            return (json.dumps(parsed["offer"] if mode == "own" else "c"),
                    json.dumps(parsed["restore"]))

        def panel(rule, mode, block):
            return score(*expressions(rule, mode), mode, block)

        for task, rows in held.items():
            groups = [tuple(map(tuple, block)) for block in rows]
            _require(all(len(b) == 12 for b in groups), task)
            _require(all(len(row) == 4 and all(type(x) is int and 0 <= x <= 3 for x in row)
                         for block in groups for row in block), (task, "counts"))
            expected = {mode: _mode(mode, tracks, groups, panel, estimate) for mode in _MODES}
            result = dict(results=expected, approvals=_approvals(options, groups, panel))
            _match(answers[task], result, task)
            score.cache_clear()
    except (KeyError, TypeError, AttributeError, IndexError, ArithmeticError) as exc:
        raise ValueError("Malformed curve inputs") from exc
    return True
