"""Exposed-panel feasibility pilot. Stdout JSON only. Run with --self-test first.

No file discovery, new cohort, model call or result table. All gains and losses are
percentage points per comparison. Oracles use the evaluation labels, only AFTER
freezing each fitted method. They bound in-sample improvement, not future gains.
"""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from math import ceil, sqrt
from pathlib import Path
from statistics import fmean, stdev


ROOT = Path(__file__).resolve().parents[2]
PANELS = {2025: "trial-learning", 2024: "generator-inheritance", 2008: "index-transfer"}
SALT = "vf-direct-pairs-v1"
MARGIN = 0.01
FOLDS = 5


def order(year, topic, query, start):
    prefix = f"{SALT}|{year}|{topic}|{query}|{start}|"
    return sorted(range(16), key=lambda i: sha256((prefix + str(i)).encode("ascii")).digest())


def compare(year, row):
    topic, reviews = row["topic"], row["reviews"]
    if type(topic) is not int or len(reviews) != 6:
        raise ValueError("invalid group")
    offers = Counter()
    for query, pools in enumerate(reviews):
        if len(pools) != 9 or any(len(pool) != 16 or any(
                type(v) is not int or not 0 <= v <= 10000 for v in pool) for pool in pools):
            raise ValueError("invalid pool")
        for start in (0, 3, 6):
            ranks = order(year, topic, query, start)
            for a, b in zip(ranks[::2], ranks[1::2]):
                offers[tuple(p[b] - p[a] for p in pools[start:start + 3])] += 1
    if sum(offers.values()) != 144:
        raise ValueError("unexpected comparison count")
    return offers


def read_panels():
    groups, inventory = {}, {}
    for year, slug in PANELS.items():
        raw = (ROOT / slug / "panel.json").read_bytes()
        rows = json.loads(raw)["rows"]
        if not rows or len({r["topic"] for r in rows}) != len(rows):
            raise ValueError("missing or duplicate topics")
        inventory[year] = {"groups": len(rows), "sha256_bytes": sha256(raw).hexdigest()}
        for row in rows:
            groups[year, row["topic"]] = compare(year, row)
    return groups, inventory


def pool(groups):
    total = Counter()
    for offers in groups.values():
        total.update(offers)
    return total


def yes(*args):
    return True


def no(*args):
    return False


def strict(x):
    return x > 0


def nonstrict(x):
    return x >= 0


def strict_review(x, y):
    return x + y > 0


def nonstrict_review(x, y):
    return x + y >= 0


def sign(x):
    return int(x > 0) - int(x < 0)


def coarse(x):
    return sign(x) * (1 + int(abs(x) > 1000))


FIXED = {
    "all": (yes, yes), "none": (no, no), "all_withdraw": (yes, no),
    "all_review": (yes, strict_review),
    "strict": (strict, strict_review), "nonstrict": (nonstrict, nonstrict_review),
    "strict_continue": (strict, yes), "nonstrict_continue": (nonstrict, yes),
    "strict_nonstrict": (strict, nonstrict_review),
    "nonstrict_strict": (nonstrict, strict_review),
}


def learn(train, mode="xy"):
    """Exact empirical optimum for nested cells. An observed tie selects no.

    For a fixed x cell, a trial gains sum(y) plus the positive sum of z in
    each subcell where we continue. No decision ever uses a test outcome.
    """
    transform = {"xy": int, "x": int, "sign": sign, "coarse": coarse}[mode]
    def key(x, y):
        return transform(x), 0 if mode == "x" else transform(y)

    gain, last = Counter(), Counter()
    for (x, y, z), count in train.items():
        gain[transform(x)] += y * count
        last[key(x, y)] += z * count
    for (a, _), credit in last.items():
        gain[a] += max(0, credit)

    def gate(x):
        a = transform(x)
        return gain[a] > 0 if a in gain else strict(x)

    def review(x, y):
        k = key(x, y)
        if k in last:
            return last[k] > 0
        return strict(x) if mode == "x" else strict_review(x, y)
    return gate, review


def trained(train):
    policies = dict(FIXED)
    for mode in ("xy", "x", "sign", "coarse"):
        gate, review = learn(train, mode)
        policies["emp_" + mode] = gate, review
        policies["emp_" + mode + "_continue"] = gate, yes
        policies["emp_strict_" + mode] = strict, review
        policies["emp_nonstrict_" + mode] = nonstrict, review
    return policies


def costs(offers, policy):
    gate, review = policy
    total = 0
    for (x, y, z), n in offers.items():
        b = gate(x)
        c = b and review(x, y)
        total += n * (max(y, 0) - b*y + max(z, 0) - c*z)
    return total


def clairvoyant(offers, gate=None):
    """If even future gains are known, trying a harmful y still costs -y."""
    total = 0
    for (x, y, z), n in offers.items():
        reject, trial = max(y, 0) + max(z, 0), max(-y, 0)
        total += n * (min(reject, trial) if gate is None else trial if gate(x) else reject)
    return total


def evaluate(train, held):
    if not held or not train or train.keys() & held.keys():
        raise ValueError("empty partition or overlapping groups")
    methods = trained(pool(train))
    results = {}
    for k, offers in held.items():
        results[k] = {name: costs(offers, policy) for name, policy in methods.items()}

    # Retrospective bounds. Fit once to the entire held-out partition, NOT per group.
    sample = pool(held)
    lookup = {mode: learn(sample, mode) for mode in ("xy", "x", "sign", "coarse")}
    for k, offers in held.items():
        vals = results[k]
        vals["oracle_future"] = clairvoyant(offers)
        for mode, policy in lookup.items():
            vals["oracle_" + mode] = costs(offers, policy)
        fixed = {}
        for name, (gate, _) in methods.items():
            if gate not in fixed:
                fixed[gate] = {"xy": costs(offers, (gate, lookup["xy"][1])),
                               "x": costs(offers, (gate, lookup["x"][1])),
                               "future": clairvoyant(offers, gate)}
            for mode, cost in fixed[gate].items():
                vals[name + "/oracle_" + mode] = cost
        results[k] = {name: v/(200 * sum(offers.values())) for name, v in vals.items()}
    return results


def distribution(values):
    n = len(values)
    sd = stdev(values) if n > 1 else None
    se = None if sd is None else sd / sqrt(n)
    return {"mean_pp": fmean(values), "group_se_pp": se}


def difference(records, baseline, target):
    vals = [r[baseline] - r[target] for r in records]
    out = distribution(vals)
    out.update({"improved": sum(v > 0 for v in vals), "worse": sum(v < 0 for v in vals),
                "tied": vals.count(0.0)})
    se = out["group_se_pp"]
    if se is not None:
        half = 1.96 * se
        out.update({"half95_pp": half, "width95_pp": 2*half,
                    "lower95_pp": out["mean_pp"]-half,
                    "mean_needed_for_lower95_above_margin_pp": MARGIN+half,
                    "groups_for_half95_at_most_margin": ceil(len(vals)*(half/MARGIN)**2)})
    return out


def signs(held):
    out = {}
    for name, gate in (("all", yes), ("strict", strict), ("nonstrict", nonstrict)):
        group_counts = []
        for offers in held.values():
            counts = Counter()
            for (x, y, z), count in offers.items():
                if gate(x):
                    counts["n"] += count
                    counts["x_zero"] += count*(x == 0)
                    counts["sum_zero"] += count*(x + y == 0)
                    for stage, gain in (("y", y), ("z", z), ("y_plus_z", y+z)):
                        counts[stage+"_positive"] += count*(gain > 0)
                        counts[stage+"_negative"] += count*(gain < 0)
            group_counts.append(counts)
        out[name] = {k: sum(c[k] for c in group_counts) for k in (
            "n", "x_zero", "sum_zero", "y_positive", "y_negative",
            "z_positive", "z_negative", "y_plus_z_positive", "y_plus_z_negative")}
        for stage in ("y", "z", "y_plus_z"):
            out[name][stage+"_both_sign_groups"] = sum(
                c[stage+"_positive"] > 0 and c[stage+"_negative"] > 0 for c in group_counts)
    return out


def summarize(parts, target):
    results, sizes = {}, []
    for train, held in parts:
        if results.keys() & held.keys():
            raise ValueError("a group was evaluated twice")
        results.update(evaluate(train, held))
        sizes.append({"train_groups": len(train), "held_groups": len(held)})
    if results.keys() != target.keys():
        raise ValueError("incomplete target")
    rows = [results[k] for k in sorted(results)]
    names = [name for name in rows[0] if "/" not in name]
    estimates = {name: distribution([r[name] for r in rows]) for name in names}
    paired = {base: {name: difference(rows, base, name) for name in names if name != base}
              for base in ("strict", "nonstrict", "emp_xy", "emp_x", "emp_sign", "emp_coarse")}
    review, adaptive = {}, {}
    for name in names:
        if name.startswith("oracle_"):
            continue
        review[name] = {mode: difference(rows, name, name + "/oracle_" + mode)
                        for mode in ("future", "xy", "x")}
        adaptive[name] = {mode: difference(rows, name, "oracle_" + mode)
                          for mode in ("future", "xy", "x")}
    return {"groups": len(rows), "partitions": sizes, "loss": estimates,
            "paired_baseline_minus_target": paired, "same_trial_baseline_minus_oracle": review,
            "free_trial_baseline_minus_oracle": adaptive}


def pilot():
    groups, inventory = read_panels()
    out = {
        "inventory": inventory, "pair_salt": SALT, "margin_pp": MARGIN,
        "notes": [
            "Exposed development data only. Index-transfer uses 2008 as the orientation year.",
            "Held-year fits pool all other years. Citation-only fits omit index-transfer.",
            "Within-year five-fold cross-fitting assigns (topic-1) modulo 5. Each group tested once.",
            "Empirical cells: x alone, exact x and y, signs, or signs split at abs(value)>1000 BP.",
            "Empirical ties reject/withdraw. Unseen cells use strict actions, x>0 for x-only review.",
            "Oracles fit each test partition as a whole after evaluation. No oracle enters training.",
            "Future oracle knows y and z before trial. Same-trial oracles hold the baseline gate fixed.",
            "An x-only review contrast for a baseline using y is not an upper bound for that baseline.",
            "Positive paired means indicate lower target loss. Marginal and paired SE use groups.",
            "1.96*SE is a conditional precision diagnostic, without multiplicity or chain variation.",
            "Cross-fit training sets overlap. Oracle selections are optimistic. No confirmatory inference.",
        ],
        "years": {},
    }
    for year in PANELS:
        target = {k: v for k, v in groups.items() if k[0] == year}
        other = {k: v for k, v in groups.items() if k[0] != year}
        by_group = []
        for fold in range(FOLDS):
            held = {k: v for k, v in target.items() if (k[1]-1) % FOLDS == fold}
            by_group.append(({k: v for k, v in target.items() if k not in held}, held))
        data = {"support": signs(target), "leave_year": summarize([(other, target)], target),
                "crossfit": summarize(by_group, target)}
        if year in (2024, 2025):
            previous = {k: v for k, v in other.items() if k[0] != 2008}
            data["citation_only"] = summarize([(previous, target)], target)
        out["years"][year] = data
    return out


def self_test():
    assert order(2025, 1, 0, 0) == [1,13,3,0,7,2,8,12,14,6,10,15,11,9,4,5]
    assert order(2024, 23, 5, 6) == [3,6,8,15,0,12,1,14,11,13,7,10,9,5,4,2]
    reviews = [[[0]*16 for _ in range(9)] for _ in range(6)]
    for i in range(3):
        reviews[0][i][13] = i+1
    assert compare(2025, {"topic":1, "reviews":reviews}) == Counter({(1,2,3):1, (0,0,0):143})
    example = Counter({(1,2,3):2, (1,2,-5):1, (1,-1,-4):1})
    assert costs(example, FIXED["none"]) == 12
    assert costs(example, FIXED["all"]) == 10
    assert costs(example, learn(example)) == 6
    assert costs(example, learn(example, "x")) == 7
    assert clairvoyant(example) == 0 and clairvoyant(example, strict) == 1
    assert clairvoyant(Counter({(1,-5,8):1})) == 5
    # A two-by-two table has four gate maps and sixteen nested review maps.
    from itertools import product
    tiny = example + Counter({(0,-1,2):3, (0,2,-3):5, (1,2,-1):1})
    exhaustive = []
    for bits in product([False, True], repeat=6):
        gate = lambda x: bits[x]
        review = lambda x, y: bits[2 + x*2 + (y > 0)]
        exhaustive.append(costs(tiny, (gate, review)))
    assert min(exhaustive) == costs(tiny, learn(tiny))
    tie = Counter({(0,3,-4):1})
    assert costs(tie, FIXED["strict"]) == 3 and costs(tie, FIXED["nonstrict"]) == 4
    assert costs(tie, (no, yes)) == 3 and costs(tie, learn(tie)) == 0
    assert not learn(Counter({(0,0,0):1}))[0](0)
    assert costs(Counter({(4,-4,3):1}), FIXED["strict"]) == 7
    assert costs(Counter({(4,-4,3):1}), FIXED["nonstrict"]) == 4
    train, held = {1: Counter({(1,2,7):1})}, {2: Counter({(1,2,-8):1})}
    vals = evaluate(train, held)[2]
    assert vals["emp_xy"] == 8/200 and vals["oracle_xy"] == 0
    assert vals["emp_xy/oracle_xy"] == 0
    try:
        evaluate(train, train)
    except ValueError:
        pass
    else:
        raise AssertionError("leakage allowed")
    test = difference([{"a":1,"b":0}, {"a":0,"b":1}], "a", "b")
    assert test["mean_pp"] == 0 and abs(test["group_se_pp"]-1) < 1e-12
    assert test["improved"] == test["worse"] == 1
    print("paired-method pilot self-test passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    if parser.parse_args().self_test:
        self_test()
    else:
        print(json.dumps(pilot(), sort_keys=True, allow_nan=False))
