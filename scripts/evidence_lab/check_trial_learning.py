"""Independent point audit of trial-learning scores from aggregate bibliographic tables.

Standard library only. Reconstructs both loss tensors and the eight contrasts,
without reading model calls or individual papers. This does not verify original
annotations, training decisions, inference costs or uncertainty intervals.
"""
from __future__ import annotations

import argparse
from fractions import Fraction
from hashlib import sha256
from itertools import permutations
import json
from math import fsum, isfinite
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
STUDY = "docs/rsi/trial-learning"
CHAINS = range(1, 7)
MODELS = ("record", "shuffled", "state")
LEARNED = (*MODELS, "empirical")
ZERO = (0, 50, (0,)*9)
FIXED = {"zero": ZERO, "keep": (10000, 50, (0,)*9), "trial_all": (-10001, 50, (-10001,)*9)}
ARMS = (*LEARNED, *FIXED)
ORDERS = tuple(permutations(range(3)))


def check(condition, message):
    if not condition:
        raise ValueError(message)


def unique(pairs):
    obj = dict(pairs)
    check(len(obj) == len(pairs), "Duplicate JSON key")
    return obj


def invalid(value):
    raise ValueError("Nonfinite JSON number")


def load(path):
    check(path.is_file() and not path.is_symlink() and path.resolve() == path.absolute(),
          "Missing or indirect "+path.name)
    data = path.read_bytes().replace(b"\r\n", b"\n")
    return json.loads(data, object_pairs_hook=unique, parse_constant=invalid), sha256(data).hexdigest()


def rule_key(rule):
    check(type(rule) is dict and set(rule) == {"gate", "carry", "cuts"}, "Rule fields")
    gate, carry, cuts = rule["gate"], rule["carry"], rule["cuts"]
    check(type(carry) is int and 0 <= carry <= 100 and type(cuts) is list and len(cuts) == 9
          and all(type(v) is int and -10001 <= v <= 10000 for v in [gate, *cuts]), "Rule parameters")
    return gate, carry, tuple(cuts)


def histories(paths):
    """Reconstruct six checkpoints and exactly 13 physical proposals per chain."""
    check(set(paths) == {f"{c}-{a}" for c in CHAINS for a in LEARNED}, "History coverage")
    keys, physical, failures = {}, {}, {}
    for c in CHAINS:
        for name, rule in FIXED.items():
            keys[c, name] = [rule]*6
        for arm in LEARNED:
            path = paths[f"{c}-{arm}"]
            check(type(path) is list and len(path) == 5, "History length")
            states = [ZERO]
            for g, event in enumerate(path, start=1):
                before, after = rule_key(event["before"]), rule_key(event["after"])
                check(states[-1] == before, "Broken parent lineage")
                error = event["error"]
                check(error is None or type(error) is str and error.strip(), "Failure status")
                check((event["proposal"] is None) == bool(error), "Proposal status")
                proposal = before if error else rule_key(event["proposal"])
                check(after in (before, proposal), "Retained state is neither parent nor proposal")
                states.append(after)
                if arm == "empirical":
                    check(event.get("slot") is None, "Empirical receipt")
                    continue
                slot = f"g{g}-c{c}-"+("shared" if g == 1 else arm)
                check(event["slot"] == slot, "Physical slot order")
                identity = (before, proposal, after, error)
                check(physical.setdefault(slot, identity) == identity, "Shared first call differs")
                if error:
                    failures[slot] = error
            keys[c, arm] = states
    check(len(physical) == 78, "Expected 78 physical slots")
    by_chain = {}
    for c in CHAINS:
        slots = [f"g1-c{c}-shared"]+[f"g{g}-c{c}-{a}" for g in range(2, 6) for a in MODELS]
        by_chain[c] = [physical[slot][:2] for slot in slots]
    cross = {c: [pair for donor in CHAINS if donor != c for pair in by_chain[donor]] for c in CHAINS}
    return keys, cross, failures


def loss_totals(triples, rules):
    """Unscaled integer two-period losses over all six role assignments.

    For each distinct x,y, the same trial and continuation actions apply.
    Aggregate the signed y and z sums, without collapsing repeated slots or
    treating tied permutations as a single observation.
    """
    groups = {}
    positive = 0
    for triple in triples:
        for i, j, k in ORDERS:
            x, y, z = triple[i], triple[j], triple[k]
            positive += max(y, 0)+max(z, 0)
            values = groups.setdefault((x, y), [0, 0])
            values[0] += y
            values[1] += z
    terms = []
    for (x, y), (trial_sum, terminal_sum) in groups.items():
        row = 0 if x < 0 else 2 if x > 0 else 1
        col = 0 if y < 0 else 2 if y > 0 else 1
        terms.append((x, y, 3*row+col, trial_sum, terminal_sum))
    results = {}
    for rule in rules:
        gate, carry, cuts = rule
        cost = positive
        for x, y, cell, trial_sum, terminal_sum in terms:
            if x > gate:
                cost -= trial_sum
                if carry*(x-y) > 100*(cuts[cell]-y):
                    cost -= terminal_sum
        results[rule] = cost
    return results


def period(pools, rules):
    """The first method is the reference. Compare each of the other 15 with it."""
    check(len(pools) == 3 and all(type(row) is list and len(row) == 16
          and all(type(v) is int and 0 <= v <= 10000 for v in row) for row in pools), "Pool scores")
    changes = [[v-pool[0] for v in pool[1:]] for pool in pools]
    return loss_totals(zip(*changes, strict=True), rules)


def gains(periods, offers):
    """Round a difference once per replacement and period. Ties round to even."""
    return [tuple(round(Fraction(t[old]-t[new], 180)) for t in periods) for old, new in offers]


def reconstruct(rows, keys, cross):
    check(type(rows) is list and len(rows) >= 2, "At least two groups required")
    primary = {f"{c}-{a}": [[] for _ in range(6)] for c, a in keys}
    direct = {tag: [[] for _ in range(6)] for tag in primary}
    policies = {c: {r for a in ARMS for r in keys[c, a]} for c in CHAINS}
    all_rules = set().union(*policies.values())
    all_rules.update(r for offers in cross.values() for change in offers for r in change)
    for index, row in enumerate(rows, start=1):
        check(type(row["topic"]) is int and row["topic"] == index, "Group order")
        reviews = row["reviews"]
        check(type(reviews) is list and len(reviews) == 6, "Six reviews per group")
        first = {r: 0 for r in all_rules}
        second = {c: dict.fromkeys(policies[c], 0) for c in CHAINS}
        for review in reviews:
            check(type(review) is list and len(review) == 9, "Nine pools per review")
            periods = [period(review[i:i+3], all_rules) for i in (0, 3, 6)]
            for r in first:
                first[r] += sum(t[r] for t in periods)
            for c in CHAINS:
                check(len(cross[c]) == 65, "Foreign offers")
                offers = gains(periods, cross[c])
                values = loss_totals(offers, policies[c])
                for r, value in values.items():
                    second[c][r] += value
        # All reviews have equal denominators, so summing their exact numerators
        # before dividing implements a mean over reviews with no early rounding.
        for (c, arm), series in keys.items():
            tag = f"{c}-{arm}"
            for g, r in enumerate(series):
                primary[tag][g].append(second[c][r]/(6*65*6*200))
                direct[tag][g].append(first[r]/(6*3*15*6*200))
    return primary, direct


def estimates(primary, direct):
    """Equal weight to each group and path. Positive differences favour record."""
    def mean(arm, g, table=primary):
        rows = [table[f"{c}-{arm}"][g] for c in CHAINS]
        return fsum(fsum(row)/len(row) for row in rows)/len(rows)

    def acceleration(arm):
        return 2*mean(arm, 3)-mean(arm, 1)-mean(arm, 5)

    last = mean("record", 5)
    result = {"end_"+a: mean(a, 5)-last for a in ("shuffled", "state", "empirical", "zero")}
    result["end_g1"] = mean("record", 1)-last
    for arm in ("state", "shuffled"):
        result["accel_"+arm] = acceleration("record")-acceleration(arm)
    result["direct_zero"] = mean("zero", 5, direct)-mean("record", 5, direct)
    return result


def compare(expected, actual, label):
    if type(expected) is dict:
        check(type(actual) is dict and expected.keys() == actual.keys(), label+" keys")
        return max(compare(v, actual[k], label+"."+k) for k, v in expected.items())
    if type(expected) is list:
        check(type(actual) is list and len(expected) == len(actual), label+" shape")
        return max(compare(v, actual[i], f"{label}[{i}]") for i, v in enumerate(expected))
    check(type(actual) in (float, int) and isfinite(actual) and abs(expected-actual) <= 1e-10,
          label+" differs")
    return abs(expected-actual)


def verify(root=ROOT):
    base = Path(root).resolve()/STUDY
    panel, panel_hash = load(base/"panel.json")
    decisions, decisions_hash = load(base/"decisions.json")
    keys, cross, failed = histories(decisions["histories"])
    primary, direct = reconstruct(panel["rows"], keys, cross)
    points = estimates(primary, direct)
    observed, results_hash = load(base/"results.json")
    contrasts = {k: v["pp"] for k, v in observed["statistics"]["contrasts"].items()}
    error = max(compare(primary, observed["primary"], "primary"), compare(direct, observed["direct"], "direct"),
                compare(points, contrasts, "contrasts"))
    n = len(panel["rows"])
    return dict(panel_sha256=panel_hash, decisions_sha256=decisions_hash, results_sha256=results_hash,
                groups=n, reviews=6*n, slots=78, failed_slots=failed, changes_per_chain=65,
                verified_losses=2*len(primary)*6*n, estimates=points, max_abs_error=error)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help="Repository or archive root")
    print(json.dumps(verify(parser.parse_args().root), sort_keys=True, indent=2))
