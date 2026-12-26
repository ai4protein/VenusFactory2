"""Independent offline check of the two review-inheritance transfer endpoints.

Run from the research tree. --self-test uses only in-memory constructed panels.
The default reads the supplied numerical panels, frozen fits and donor histories.
It does not import project code, access a model or modify the archive.
"""
from __future__ import annotations

import argparse
from collections import Counter
from copy import deepcopy
from fractions import Fraction
from hashlib import sha256
import json
from math import atan, fsum, isfinite, pi, sin, sqrt
from pathlib import Path
from statistics import stdev
import unittest


ENDPOINTS = ("expert", "index09")
PATHS = range(1, 7)
ROUNDS = range(6)
ARMS = ("inherit", "reset", "inherit_state", "reset_state")
MODELS = ARMS + tuple("common_"+a for a in ARMS)
METHODS = MODELS + ("x", "xy", "continue")
SIZE = 468
PARTS = ("reject_trial", "reject_final", "trial_harm", "false_accept", "false_rollback")
# Signed weights on loss. A positive contrast favors inherited review with feedback.
PLAN = {
    "g1": ((1, "inherit", 1), (-1, "inherit", 5)),
    "reset": ((1, "reset", 5), (-1, "inherit", 5)),
    "state": ((1, "inherit_state", 5), (-1, "inherit", 5)),
    "continue": ((1, "continue", 5), (-1, "inherit", 5)),
    "x": ((1, "x", 5), (-1, "inherit", 5)),
    "xy": ((1, "xy", 5), (-1, "inherit", 5)),
    "late": ((1, "inherit", 3), (-1, "inherit", 5)),
    "interaction": ((1, "reset", 5), (-1, "inherit", 5),
                    (-1, "reset_state", 5), (1, "inherit_state", 5)),
    "common_g1": ((1, "common_inherit", 1), (-1, "common_inherit", 5)),
    "common_reset": ((1, "common_reset", 5), (-1, "common_inherit", 5)),
}
STRICT = {"late", "continue", "interaction"}


def require(test, label):
    if not test:
        raise ValueError(label)


def critical():
    """Solve the t(5) upper tail at 0.05/(2*20) by bisection."""
    low, high = 0., 20.
    for _ in range(70):
        t = (low+high)/2
        theta = atan(sqrt(5)/t)
        tail = (3*theta/8-sin(2*theta)/4+sin(4*theta)/32)/(3*pi/8)
        if tail > .05/(2*len(PLAN)*len(ENDPOINTS)):
            low = t
        else:
            high = t
    return round((low+high)/2, 10)


T = critical()


def bank(histories):
    """Collapse the three first-round links per supplier, not repeated offers."""
    result = []
    for half in ((1, 2, 3), (4, 5, 6)):
        offers = {}
        for c in half:
            for a in ("active", "frozen", "state"):
                path = histories[f"{c}-{a}"]
                require(len(path) == 5, "donor history length")
                for g, event in enumerate(path, 1):
                    name = f"g{g}-c{c}-"+("shared" if g == 1 else a)
                    require(name == event["slot"] and bool(event["error"]) == (event["proposal"] is None),
                            "donor identity or status")
                    old, new = event["before"], event["proposal"] or event["before"]
                    pair = tuple((v["gate"], v["carry"], tuple(v["cuts"])) for v in (old, new))
                    require(offers.setdefault(name, pair) == pair, "inconsistent shared offer")
        require(len(offers) == 39, "donor fold count")
        result.append(Counter(offers.values()))
    return result


def ordered(review, suppliers):
    """Compute a signed reward difference. Common opportunity costs cancel."""
    require(len(review) == 9 and all(len(pool) == 16 and
            all(type(x) is int and 0 <= x <= 10000 for x in pool) for pool in review), "pool shape")
    scores = {}
    for fold in suppliers:
        for pair in fold:
            for rule in pair:
                if rule in scores:
                    continue
                gate, carry, cuts = rule
                values = []
                for start in (0, 3, 6):
                    reward = 0
                    for j in range(1, 16):
                        x, y, z = (p[j]-p[0] for p in review[start:start+3])
                        cell = (0 if x < 0 else 6 if x > 0 else 3)+(0 if y < 0 else 2 if y > 0 else 1)
                        if x > gate:
                            reward += y
                            if carry*(x-y) > 100*(cuts[cell]-y):
                                reward += z
                    values.append(reward)
                scores[rule] = values
    for fold in suppliers:
        out = Counter()
        for (old, new), multiplicity in fold.items():
            gains = tuple(round(Fraction(b-a, 30)) for a, b in zip(scores[old], scores[new], strict=True))
            out[gains] += multiplicity
        yield out


def judge_keys(fold):
    """Put fitted decisions on the same integer scale for exact tie handling."""
    result = {}
    for c in PATHS:
        for name in METHODS:
            for g in ROUNDS:
                if name in MODELS:
                    r = fold["fits"][f"{c}-{name}"][g]["rule"]
                    key = r["carry"], 100*r["cut"], tuple(map(tuple, r["regions"]))
                elif name == "continue" or fold[name] is None:
                    key = 100, 0, ()
                elif name == "x":
                    key = 100, 100*fold["x"], ()
                else:
                    key = 50, 50*fold["xy"], ()
                result[c, name, g] = key
    return result


def outcomes(key, cases):
    w, cutoff, regions = key
    parts = dict.fromkeys((*PARTS, "tried", "withdrawn"), 0)
    choices = []
    for (x, y, z), n in cases.items():
        if x <= 0:
            parts["reject_trial"] += n*max(0, y)
            parts["reject_final"] += n*max(0, z)
            choices.append(0)
            continue
        parts["tried"] += n
        parts["trial_harm"] += n*max(0, -y)
        correction = sum(d for low, high, u, v, d in regions if low <= x <= high and u <= y <= v)
        keep = 100*y+w*(x-y) > cutoff+100*correction
        choices.append(int(keep))
        parts["withdrawn"] += n*int(not keep)
        parts["false_accept"] += n*max(0, -z)*keep
        parts["false_rollback"] += n*max(0, z)*(not keep)
    return parts, choices, sum(parts[k] for k in PARTS)


def reconstruct(rows, suppliers, fits):
    require(len(rows) >= 2 and len(fits) == 2, "insufficient groups or calibration folds")
    judges = [judge_keys(fits[1-i]) for i in (0, 1)]
    losses = {m: {str(c): [[] for _ in ROUNDS] for c in PATHS} for m in METHODS}
    parts = {m: [Counter() for _ in ROUNDS] for m in METHODS}
    changes = {k: dict.fromkeys(("changed", "nonzero", "saved", "lost"), 0) for k in PLAN}
    support = []
    for i, group in enumerate(rows, 1):
        require(group["topic"] == i and len(group["reviews"]) == 6, "review group order")
        halves = [Counter(), Counter()]
        for review in group["reviews"]:
            for pool, gains in zip(halves, ordered(review, suppliers), strict=True):
                pool.update(gains)
        count = dict(group=i, positive=0, negative=0, tied=0, refused=0)
        sums = Counter()
        for half, keys in zip(halves, judges, strict=True):
            require(half.total() == SIZE//2, "incorrect number of test offers")
            for (x, _, z), n in half.items():
                category = "refused" if x <= 0 else "tied" if not z else "positive" if z > 0 else "negative"
                count[category] += n
            calculations = {rule: outcomes(rule, half) for rule in set(keys.values())}
            for (c, m, g), key in keys.items():
                detail, _, loss = calculations[key]
                parts[m][g].update(detail)
                sums[c, m, g] += loss
            for c in PATHS:
                for name, terms in PLAN.items():
                    effect = changes[name]
                    decisions = [(w, calculations[keys[c, m, g]][1]) for w, m, g in terms]
                    for j, ((_, _, z), n) in enumerate(half.items()):
                        d = -sum(w*choice[j] for w, choice in decisions)
                        if d:
                            effect["changed"] += n
                            effect["nonzero"] += n*bool(z)
                            effect["saved"] += n*max(0, d*z)
                            effect["lost"] += n*max(0, -d*z)
        support.append(count)
        for (c, m, g), numerator in sums.items():
            losses[m][str(c)][g].append(numerator/(SIZE*200))
    for series in parts.values():
        for detail in series:
            total = len(PATHS)*len(rows)*SIZE
            detail["opportunities"] = total
            detail["loss_pp"] = {name: detail[name]/(total*200) for name in PARTS}
    return losses, parts, changes, support


def average(values):
    return fsum(values)/len(values)


def margins(values):
    omitted = [average(values[:i]+values[i+1:]) for i in range(len(values))]
    return stdev(values)/sqrt(len(values)), [min(omitted), max(omitted)]


def estimate(matrix):
    chain = [average(row) for row in matrix]
    groups = [average(col) for col in zip(*matrix, strict=True)]
    a, delete_a = margins(chain)
    b, delete_b = margins(groups)
    se = sqrt(a*a+b*b)
    cells = sum(matrix, [])
    d = average(cells)
    return dict(pp=d, se=se, adjusted=[d-T*se, d+T*se], by_chain=chain, by_topic=groups,
                chain_se=a, topic_se=b, leave_chain=delete_a, leave_topic=delete_b,
                paired=dict(wins=sum(x > 0 for x in cells), losses=sum(x < 0 for x in cells),
                            ties=cells.count(0)))


def calculate(rows, suppliers, fits):
    losses, components, changes, support = reconstruct(rows, suppliers, fits)
    n = len(rows)
    means = {m: [average([v for c in PATHS for v in table[str(c)][g]]) for g in ROUNDS]
             for m, table in losses.items()}
    contrasts, bounds = {}, {}
    for name, terms in PLAN.items():
        values = [[fsum(k*losses[m][str(c)][g][i] for k, m, g in terms)
                   for i in range(n)] for c in PATHS]
        stats = estimate(values)
        diff = changes[name]
        denom = 200*len(PATHS)*SIZE*n
        require(abs(stats["pp"]-(diff["saved"]-diff["lost"])/denom) < 1e-12,
                "paired decision and loss accounts disagree")
        maximum = (diff["saved"]+diff["lost"])/denom
        threshold = 0 if name in STRICT else .01
        contrasts[name] = dict(stats, discordance=diff)
        bounds[name] = dict(pp=stats["pp"], adjusted=stats["adjusted"],
                            delete_chain=stats["leave_chain"], delete_group=stats["leave_topic"],
                            changed=diff["changed"], nonzero=diff["nonzero"],
                            fixed_disagreement_upper_pp=maximum, margin_pp=threshold,
                            enough_disagreement_mass=maximum > threshold,
                            passes=stats["adjusted"][0] > threshold)
    eligible = {key: sum(row[key] > 0 for row in support) for key in ("positive", "negative")}
    adequate = n >= 30 and min(eligible.values()) >= 10
    adjacent = [means["inherit"][g-1]-means["inherit"][g] for g in range(1, 6)]
    useful = adequate and all(bounds[name]["passes"] for name in PLAN if name not in STRICT)
    sustained = useful and all(bounds[name]["passes"] for name in STRICT) and min(adjacent[1:]) >= 0
    criteria = dict(support=adequate, useful=useful, sustained=sustained)
    expected = dict(losses=losses, components=components, support=support, means=means, adjacent=adjacent,
                    contrasts=contrasts, criteria=criteria)
    summary = dict(groups=n, supported_groups=eligible, contrasts=bounds,
                   adjacent=adjacent, criteria=criteria)
    return expected, summary


def compare(expected, actual, path):
    if isinstance(expected, dict):
        require(type(actual) is dict and actual.keys() == expected.keys(), path+" keys")
        for k, value in expected.items():
            compare(value, actual[k], path+"."+k)
    elif isinstance(expected, list):
        require(type(actual) is list and len(actual) == len(expected), path+" length")
        for i, (x, y) in enumerate(zip(expected, actual, strict=True)):
            compare(x, y, f"{path}[{i}]")
    elif type(expected) is float:
        require(type(actual) in (int, float) and isfinite(actual) and abs(expected-actual) <= 1e-11, path)
    else:
        require(type(expected) is type(actual) and expected == actual, path)


def joint(summaries):
    require(set(summaries) == set(ENDPOINTS), "both endpoints required")
    return {flag: all(summaries[endpoint]["criteria"][flag] for endpoint in ENDPOINTS)
            for flag in ("support", "useful", "sustained")}


def unique(entries):
    result = dict(entries)
    require(len(result) == len(entries), "duplicate JSON key")
    return result


def verify():
    base = Path("docs/rsi/review-inheritance")
    hashes = {}

    def read(file):
        raw = file.read_bytes()
        hashes[file.as_posix()] = sha256(raw).hexdigest()
        return json.loads(raw, object_pairs_hook=unique)

    results = read(base/"results.json")
    require(set(results) == set(ENDPOINTS), "endpoint coverage")
    panel = read(base/"panel.json")
    fits = read(base/"fits.json")
    suppliers = bank(read(base.parent/"generator-inheritance"/"decisions.json")["histories"])
    summaries = {}
    for endpoint in ENDPOINTS:
        data = panel[endpoint]
        require(len(data["rows"]) == data["meta"]["groups"], "inventory and group counts differ")
        expected, summaries[endpoint] = calculate(data["rows"], suppliers, fits)
        compare(expected, results[endpoint], endpoint)
    return dict(status="verified", sha256=hashes, endpoints=summaries,
                both_endpoints=joint(summaries), comparisons=20, critical_t5=T,
                scope="Conditional on the archived panels, fitted policies and historical donors. "
                      "The upper bound preserves all observed disagreement magnitudes and awards "
                      "every disagreement the favorable sign. It is not a bound on other policies.")


class Synthetic(unittest.TestCase):
    @staticmethod
    def fixture():
        never = (10000, 50, (0,)*9)
        always = (-10001, 50, (-10001,)*9)
        suppliers = [Counter({(never, always): 39}) for _ in range(2)]
        rules = {f"{c}-{m}": [dict(rule=dict(carry=50, regions=[],
                        cut=100 if m in ("inherit", "common_inherit") and g == 5 else 0))
                    for g in ROUNDS] for c in PATHS for m in MODELS}
        fits = [dict(x=None, xy=None, fits=rules)]*2
        reviews = [[[1000]+[1000+x]*15 for x in (100, 0, z) for _ in range(3)]
                   for z in (100, -300)*3]
        rows = [dict(topic=i, reviews=reviews) for i in range(1, 31)]
        return rows, suppliers, fits

    def test_bounds_and_gates(self):
        expected, report = calculate(*self.fixture())
        self.assertEqual(T, 5.6041654785)
        self.assertTrue(report["criteria"]["sustained"])
        for result in report["contrasts"].values():
            self.assertEqual(result["pp"], .5)
            self.assertEqual(result["adjusted"], [.5, .5])
            self.assertEqual(result["fixed_disagreement_upper_pp"], 1.)
        compare(expected, json.loads(json.dumps(expected)), "synthetic")
        changed = deepcopy(expected)
        changed["contrasts"]["g1"]["adjusted"][0] -= .01
        with self.assertRaises(ValueError):
            compare(expected, changed, "synthetic")

    def test_support_and_two_endpoint_conjunction(self):
        rows, offers, fits = self.fixture()
        _, first = calculate(rows, offers, fits)
        _, second = calculate(rows[:29], offers, fits)
        self.assertEqual(joint(dict(expert=first, index09=second)),
                         dict(support=False, useful=False, sustained=False))
        _, none = calculate(rows, [Counter({(a, a): 39}) for a, _ in list(offers[0])*2], fits)
        self.assertEqual(none["supported_groups"], dict(positive=0, negative=0))
        self.assertFalse(none["contrasts"]["state"]["enough_disagreement_mass"])

    def test_variance_and_deletions(self):
        stats = estimate([[float(c+j) for j in range(4)] for c in PATHS])
        self.assertEqual(stats["pp"], 5.)
        self.assertAlmostEqual(stats["se"]**2, 3.5/6 + (5/3)/4)
        self.assertEqual(stats["leave_chain"], [4.5, 5.5])
        self.assertEqual(stats["leave_topic"], [4.5, 5.5])
        self.assertAlmostEqual(stats["adjusted"][0], 5.-T)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--self-test", action="store_true")
    if cli.parse_args().self_test:
        unittest.main(argv=["independent_contrasts.py"], verbosity=2)
    else:
        print(json.dumps(verify(), indent=2, sort_keys=True, allow_nan=False))
