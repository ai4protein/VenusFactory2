"""Independent, read-only arithmetic audit of frozen calibration and CLEF aggregates.

Uses only frozen.json, cohort.json and results.json, and requires all three before
opening any of them. It checks the recorded fit constraints and accounting, not
the historical minimization, upstream article processing or provenance of calls.
The unmodified initial rule is the implicit G0 reference in each generation.
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import math
from collections import defaultdict
from fractions import Fraction
from functools import lru_cache
from pathlib import Path

BASE = Path(__file__).resolve().parents[2] / "docs/rsi/screening-study/calibration"
METHODS = ("Chi-Squared", "Log_Likelihood", "Odds_Ratio")
CHAINS = range(1, 7)
INITIAL = (0, 0, 0, 0)
MEAN = (-10000, 0, 50, 0)
NAMES = ("raw", "calibrated", "zero", "original", "average", "simple_fit", "keep", "replace")
TOL = 1e-8


def require(ok, issue):
    if not ok:
        raise ValueError(issue)


def unique(items):
    obj = dict(items)
    require(len(obj) == len(items), "Duplicate JSON key")
    return obj


def compare(expected, actual, path="results"):
    if isinstance(expected, dict):
        require(type(actual) is dict and expected.keys() == actual.keys(), f"{path}: different keys")
        return max((compare(value, actual[k], f"{path}/{k}") for k, value in expected.items()), default=0)
    if isinstance(expected, list):
        require(type(actual) is list and len(expected) == len(actual), f"{path}: different dimensions")
        return max((compare(x, y, f"{path}/{i}") for i, (x, y) in enumerate(zip(expected, actual))), default=0)
    if type(expected) is float:
        require(type(actual) in (int, float), f"{path}: missing value")
        error = abs(expected - actual)
        require(error <= TOL, f"{path}: arithmetic differs")
        return error
    require(type(expected) is type(actual) and expected == actual, f"{path}: mismatch")
    return 0


def parameters(obj):
    keys = ("gate", "audit", "carry", "penalty")
    require(type(obj) is dict and set(obj) == set(keys), "Unexpected policy fields")
    p = tuple(obj[k] for k in keys)
    for value, (low, high) in zip(p, ((-10000, 1000), (-1000, 1000), (0, 100), (-100, 100))):
        require(type(value) is int and low <= value <= high, "Out-of-range policy")
    return p


def checked_fit(before, fit, blocks):
    after = parameters(fit["rule"])
    require(after[0] >= before[0] and after[1:] == before[1:], "Only gate tightening is permitted")
    # G4 has seen six historical blocks. Each has 45 comparisons and five families.
    require(fit["trials"] == blocks * 45 * math.perm(5, 3), "Wrong number of training triples")
    gain, saved, missed, changed = (fit[k] for k in ("gain", "avoided", "missed", "changed"))
    require(all(type(x) in (int, float) and 0 <= x <= 1 + 1e-12 for x in (gain, saved, missed, changed)),
            "Invalid calibration cost")
    require(abs(saved - missed - gain) <= 1e-12 and saved + missed <= changed + 1e-12, "Training costs disagree")
    if not blocks or before == after:
        require(after == before and gain == saved == missed == changed == 0, "Spurious adjustment")
    else:
        require(gain > 1e-12 and changed > 0, "Unjustified gate change")
    return after


def plans(fits):
    result = {}
    simple_by_generation = {}
    for item in fits:
        g, c = item["gen"], item["chain"]
        require(type(g) is int and 1 <= g <= 4 and type(c) is int and c in CHAINS, "Invalid checkpoint")
        require((g, c) not in result and item["blocks"] == 2 * (g - 1), "Duplicate or nonhistorical fit")
        before = parameters(item["current"])
        new = checked_fit(before, item["calibrated"], item["blocks"])
        simple = checked_fit(MEAN, item["simple"], item["blocks"])
        compare(simple_by_generation.setdefault(g, item["simple"]), item["simple"], "simple calibration")
        result[g, c] = dict(raw=before, calibrated=new, zero=(0, *before[1:]), original=INITIAL,
                            average=MEAN, simple_fit=simple, keep=False, replace=True)
    require(len(result) == 24, "All six chains and four checkpoints required")
    return result


def family_changes(rows):
    groups = defaultdict(list)
    seen = set()
    for row in rows:
        key = row["domain"], row["topic"]
        require(key[0] in ("DTA", "Intervention") and key not in seen, "Invalid or duplicate topic")
        seen.add(key)
        n, budget, positives = row["n"], row["budget"], row["positives"]
        require(all(type(x) is int for x in (n, budget, positives)) and 100 <= n and budget == n // 5
                and 4 <= positives <= n, "Invalid topic counts")
        lower, upper = max(0, budget + positives - n), min(budget, positives)
        require(all(type(row[k]) is int and lower <= row[k] <= upper for k in ("parent", *METHODS)),
                "Impossible number of hits")
        groups[row["family"]].append(row)
    names = sorted(groups)
    changes = {}
    for method in METHODS:
        changes[method] = []
        for family in names:
            sample = groups[family]
            net = sum(Fraction(row[method] - row["parent"], row["positives"]) for row in sample)
            changes[method].append(net / len(sample))
    return names, changes


def accepted(policy, gate, audit):
    if isinstance(policy, bool):
        return policy
    threshold, required, carry, penalty = policy
    # Compare in hundredths of a basis point, using rational family gains.
    x, y = gate * 10000, audit * 10000
    if x <= threshold + Fraction(1, 10**9):
        return False
    adjusted = carry * x + (100 - carry) * y - penalty * abs(x - y)
    return adjusted > 100 * required + Fraction(1, 10**7)


def evaluate(changes, policy):
    """Count wrong directions by evaluation family, including each family deletion."""
    n = len(changes)
    choices = set()
    mistakes = [0] * n
    delete = [[0] * n for _ in range(n)]
    for i, j in itertools.permutations(range(n), 2):
        take = accepted(policy, changes[i], changes[j])
        if take:
            choices.add((i, j))
        for k, change in enumerate(changes):
            if k in (i, j) or change == 0 or (change > 0) == take:
                continue
            mistakes[k] += 1
            for index in (i, j, k):
                delete[index][k] += 1

    def average(wrong, families):
        loss = sum(abs(d) * count for d, count in zip(changes, wrong, strict=True))
        return float(loss / math.perm(families, 3))

    regrets = [average(mistakes, n)]
    for removed in delete:
        regrets.append(average([x - y for x, y in zip(mistakes, removed)], n - 1))
    return regrets, choices


def cost_parts(changes, raw_choices, calibrated_choices):
    require(calibrated_choices <= raw_choices, "Calibrated rule admitted an additional comparison")
    avoided, missed = Fraction(), Fraction()
    changed = 0
    for i, j in raw_choices - calibrated_choices:
        for k, gain in enumerate(changes):
            if k not in (i, j):
                changed += 1
                avoided += max(-gain, 0)
                missed += max(gain, 0)
    return avoided, missed, changed


def decision_costs(report, fits):
    """Partition G0/G4 mean regret into harmful adoption and forgone gains in pp."""
    schedules = plans(fits)
    output = {}
    for name, key in (("G0", "original"), ("G4_raw", "raw"), ("G4_calibrated", "calibrated")):
        harmed = missed = Fraction()
        trials = 0
        for method, chain in itertools.product(METHODS, CHAINS):
            gains = report["changes"][method]
            policy = schedules[4, chain][key]
            for i, j in itertools.permutations(range(len(gains)), 2):
                accept = accepted(policy, gains[i], gains[j])
                for k, delta in enumerate(gains):
                    if k == i or k == j:
                        continue
                    trials += 1
                    if accept and delta < 0:
                        harmed -= Fraction(delta)
                    if not accept and delta > 0:
                        missed += Fraction(delta)
        parts = dict(harmful_admission=float(100 * harmed / trials), missed_gain=float(100 * missed / trials))
        reference = report["generations"][-1]["overall"][key]["pp"]
        require(abs(sum(parts.values()) - reference) < 1e-9, "Regret contributions disagree")
        output[name] = parts
    return output


@lru_cache(None)
def critical(count):
    """Invert the Student t(5) integral for one or two two-sided contrasts."""
    low, high = 0.0, math.pi / 2
    for _ in range(60):
        angle = (low + high) / 2
        integral = angle + (2 / 3) * math.sin(2 * angle) + math.sin(4 * angle) / 12
        if integral < math.pi * (.5 - .025 / count):
            low = angle
        else:
            high = angle
    return math.sqrt(5) * math.tan((low + high) / 2)


def mean(values):
    return math.fsum(values) / len(values)


def stats(vectors, primary=False):
    """Summarize six paired chains, one full estimate and one deletion per family."""
    require(len(vectors) == 6 and len(vectors[0]) >= 7, "Insufficient independent units")
    by_chain = [v[0] * 100 for v in vectors]
    value = mean(by_chain)
    loo = [100 * mean(v) for v in list(zip(*vectors, strict=True))[1:]]
    center = mean(loo)
    var_f = (1 - 1 / len(loo)) * math.fsum((x - center)**2 for x in loo)
    var_c = math.fsum((x - value)**2 for x in by_chain) / (6 * 5)
    se = math.sqrt(var_f + var_c)
    answer = dict(pp=value, by_chain=by_chain, family_se=math.sqrt(var_f), chain_se=math.sqrt(var_c),
                  se=se, leave_family=[min(loo), max(loo)])
    for count, name in ((1, "ci95"), (2, "adjusted")):
        if count == 1 or primary:
            half = critical(count) * se
            answer[name] = [value - half, value + half]
    return answer


def replay(rows, fits):
    states = plans(fits)
    families, changes = family_changes(rows)
    if len(families) < 6:
        return {"topics": len(rows), "families": families, "failure": "insufficient_families"}

    @lru_cache(None)
    def simulation(method, policy):
        return evaluate(changes[method], policy)

    output = []
    for g in range(1, 5):
        results = {(c, method, name): simulation(method, states[g, c][name])
                   for c in CHAINS for method in METHODS for name in NAMES}

        def vectors(name, methods=METHODS, paired=False):
            matrix = []
            for c in CHAINS:
                effects = []
                for m in methods:
                    values = results[c, m, name][0]
                    if paired:
                        ref = results[c, m, "calibrated"][0]
                        values = [x-y for x, y in zip(values, ref, strict=True)]
                    effects.append(values)
                matrix.append([mean(col) for col in zip(*effects, strict=True)])
            return matrix

        overall = {name: stats(vectors(name)) for name in NAMES}
        difference = {name: stats(vectors(name, paired=True), g == 4 and name in ("zero", "raw"))
                      for name in NAMES if name != "calibrated"}
        by_method, omitted = {}, {}
        for name in ("raw", "zero"):
            effects = {m: stats(vectors(name, (m,), paired=True)) for m in METHODS}
            by_method[name] = effects
            omitted[name] = {m: mean([v["pp"] for other, v in effects.items() if other != m]) for m in METHODS}
        avoided = missed = Fraction()
        changed = 0
        for c, method in itertools.product(CHAINS, METHODS):
            a, b, k = cost_parts(changes[method], results[c, method, "raw"][1], results[c, method, "calibrated"][1])
            avoided += a
            missed += b
            changed += k
        trials = 18 * math.perm(len(families), 3)
        costs = dict(avoided=float(avoided * 100 / trials), missed=float(missed * 100 / trials),
                     changed=changed, opportunities=trials)
        require(abs(costs["avoided"] - costs["missed"] - difference["raw"]["pp"]) < 1e-9,
                "Inconsistent final cost accounting")
        output.append(dict(generation=g, overall=overall, difference=difference, by_method=by_method,
                           omit_method=omitted, costs=costs))
    return dict(topics=len(rows), families=families,
                changes={name: list(map(float, data)) for name, data in changes.items()}, generations=output)


def verify(base):
    paths = [base / name for name in ("frozen.json", "cohort.json", "results.json")]
    for path in paths:
        require(path.is_file() and not path.is_symlink(), f"Requires existing {path.name}")
    raw = [p.read_bytes() for p in paths]
    plan, cohort, observed = (json.loads(data, object_pairs_hook=unique) for data in raw)
    expected = replay(cohort["rows"], plan["fits"])
    error = compare(expected, observed)
    summary = dict(sha256={p.name: hashlib.sha256(b).hexdigest() for p, b in zip(paths, raw)},
                   families=len(expected["families"]), topics=expected["topics"], max_abs_error=error,
                   coverage="Aggregate topic counts and frozen parameters only. No refitting or reconstruction "
                            "of raw rankings, model provenance, or chronology.")
    if "failure" in expected:
        summary["failure"] = expected["failure"]
    else:
        final = expected["generations"][-1]
        summary.update(verified_fits=24, methods=list(METHODS), chains=6,
                       G0_initial_regret_pp=final["overall"]["original"]["pp"],
                       G4_raw_regret_pp=final["overall"]["raw"]["pp"],
                       G4_calibrated_regret_pp=final["overall"]["calibrated"]["pp"],
                       G4_costs=final["costs"],
                       regret_components_pp=decision_costs(expected, plan["fits"]),
                       primary={name: final["difference"][name] for name in ("raw", "zero")})
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", type=Path, default=BASE)
    print(json.dumps(verify(parser.parse_args().study), indent=2))
