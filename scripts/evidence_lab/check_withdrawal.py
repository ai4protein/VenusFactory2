"""Independent check of the two-stage withdrawal scores and four point contrasts.

Reads only archived numerical tables and rule histories. No imports of the
ranking, scoring or inference software. This checks numerical consistency,
not annotation provenance, model identity, or uncertainty intervals.
"""
from __future__ import annotations

import argparse
from fractions import Fraction
from hashlib import sha256
from itertools import combinations, permutations
import json
from math import isfinite
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
ARMS = ("record", "replay", "permuted", "state", "empirical")
CHAINS = range(1, 7)
TAGS = tuple(f"{c}-{arm}" for c in CHAINS for arm in ARMS)
BANK = [[int(i in subset) for i in range(5)]
        for n in (5, 1, 2) for subset in combinations(range(5), n)]
G0 = dict(gate=-10001, carry=50, cuts=[0]*9)
HISTORY = {
    "decisions.json": "610c0b48ed881fadb7842345c08bf42c8c561e89b3cf4f89e146c1b317dd1b50",
    "dispatch.json": "e8fb448ba5dae220c85a9d4838efaa14aa092c05da7e1d1dd3a4680e048ce059",
    "locked.json": "312faf1fd165d777310d358b9c507af5353136aa75898024b05a8d1cd7339a42",
}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def distinct(pairs):
    result = dict(pairs)
    check(len(result) == len(pairs), "Duplicate JSON key")
    return result


def invalid(value):
    raise ValueError("Invalid JSON number")


def read(path):
    check(path.is_file() and not path.is_symlink() and path.resolve() == path.absolute(),
          "Missing or indirect input "+path.name)
    return path.read_bytes().replace(b"\r\n", b"\n")


def decode(data):
    return json.loads(data, object_pairs_hook=distinct, parse_constant=invalid)


def compare(expected, actual, path):
    """Compare only specified fields, requiring exact ordering, counts and integer gains."""
    if type(expected) is dict:
        check(type(actual) is dict and expected.keys() <= actual.keys(), path+" fields")
        return max((compare(v, actual[k], path+"."+k) for k, v in expected.items()), default=0.)
    if type(expected) is list:
        check(type(actual) is list and len(actual) == len(expected), path+" shape")
        return max((compare(v, actual[i], f"{path}[{i}]") for i, v in enumerate(expected)), default=0.)
    if type(expected) is float:
        check(type(actual) in (float, int) and isfinite(actual) and abs(expected-actual) <= 1e-10,
              path+" differs")
        return abs(expected-actual)
    check(type(actual) is type(expected) and actual == expected, path+" differs")
    return 0.


def rule_key(rule):
    check(type(rule) is dict and set(rule) == {"gate", "carry", "cuts"}, "Rule fields")
    cuts = rule["cuts"]
    check(type(cuts) is list and len(cuts) == 9 and type(rule["carry"]) is int
          and 0 <= rule["carry"] <= 100 and all(type(x) is int and -10001 <= x <= 10000
                                               for x in [rule["gate"], *cuts]), "Rule parameters")
    return rule["gate"], rule["carry"], tuple(cuts)


def accept(rule, x, y):
    gate, carry, cuts = rule
    row = 0 if x < 0 else 2 if x > 0 else 1
    col = 0 if y < 0 else 2 if y > 0 else 1
    return x > gate and 100*(y-cuts[3*row+col]) + carry*(x-y) > 0


def changes(histories):
    """Retain every attempted replacement, including duplicates and failures."""
    result = []
    for g in range(2, 5):
        for c in CHAINS:
            record = histories[f"{c}-truth"][g-1]
            check(record["slot"] == f"g{g}-c{c}-truth", "Historical slot order")
            before, candidate = rule_key(record["before"]), record["proposal"]
            check((candidate is None) == bool(record["error"]), "Historical failure")
            result.append((before, before if candidate is None else rule_key(candidate)))
    return result


def checkpoints(histories):
    result = {}
    for tag in TAGS:
        path = histories[tag]
        check(len(path) == 5, "Incomplete checkpoint history")
        keys = [rule_key(G0)]
        for event in path:
            check(rule_key(event["before"]["rule"]) == keys[-1], "Discontinuous checkpoint history")
            keys.append(rule_key(event["after"]["rule"]))
        result[tag] = keys
    return result


def pool_scores(pool, weights, strict):
    n = len(pool)
    check(n >= 10 and all(type(item) is list and len(item) == 7 and all(type(x) is int for x in item)
                          and 0 <= item[6] <= item[5] <= 10000 for item in pool), "Pool shape or credit")
    for j in range(5):
        check({item[j] for item in pool} == set(range(1, n+1)), "Invalid ranking")
    ranks = [[10**9//(60+r) for r in item[:5]] for item in pool]
    scores = []
    for w in weights:
        cols = [j for j, v in enumerate(w) if v]
        # Stable ordering uses the input document order for exact RRF ties.
        top = sorted(range(n), key=lambda i: -sum(ranks[i][j] for j in cols))[:10]
        scores.append(round(Fraction(sum(pool[i][6 if strict else 5] for i in top), 10)))
    return scores


def period_gains(pool_values, replacements):
    """Signed regret reduction, rounded only after summing all 90 comparisons."""
    check(len(pool_values) == 3 and all(len(row) == 16 for row in pool_values), "Period shape")
    gains = [[v-r[0] for v in r[1:]] for r in pool_values]
    utilities = {}
    for pair in replacements:
        for rule in pair:
            if rule in utilities:
                continue
            # The positive-part term of regret cancels between the two rules.
            utilities[rule] = sum(z for values in permutations(gains)
                                  for x, y, z in zip(*values, strict=True) if accept(rule, x, y))
    return [round(Fraction(utilities[new]-utilities[old], 90)) for old, new in replacements]


def totals(rule, periods):
    """Integer sums. Loss and withdrawal divide by 200 per case, final by 100."""
    first, final, withdrawn = 0, 0, 0
    for values in permutations(periods):
        for x, y, z in zip(*values, strict=True):
            b = int(x > rule[0])
            c = int(accept(rule, x, y))
            first += max(0, y)-b*y
            final += max(0, z)-c*z
            withdrawn += (c-b)*z
    return first+final, final, withdrawn


def estimates(losses, n_topics):
    denominator = len(CHAINS)*n_topics*6*18*200
    result = {}
    for ref in ("replay", "state"):
        end, acceleration = 0, 0
        for c in CHAINS:
            record, other = losses[f"{c}-record"], losses[f"{c}-{ref}"]
            end += other[5]-record[5]
            acceleration += (2*record[3]-record[1]-record[5])-(2*other[3]-other[1]-other[5])
        result["end_"+ref] = dict(pp=end/denominator)
        result["accel_"+ref] = dict(pp=acceleration/denominator)
    return result


def reconstruct(rows, replacements, keys, label):
    check(len(replacements) == 18 and label in ("graded", "strict"), "Study dimensions")
    panel = {tag: [[] for _ in range(6)] for tag in TAGS}
    losses = {tag: [0]*6 for tag in TAGS}
    topics, gains = [], []
    for row in rows:
        topic, pools = row["topic"], row[label]
        check(type(topic) is int and topic not in topics, "Topic identifier")
        check(type(pools) is list and len(pools) == 9 and all(type(p) is list and len(p) == 16
              and all(type(v) is int and 0 <= v <= 10000 for v in p) for p in pools), "Invalid pool scores")
        periods = [period_gains(pools[j:j+3], replacements) for j in (0, 3, 6)]
        topics.append(topic)
        gains.append(periods)
        cache = {}
        for tag in TAGS:
            for g, rule in enumerate(keys[tag]):
                if rule not in cache:
                    cache[rule] = totals(rule, periods)
                loss, final, withdrawal = cache[rule]
                losses[tag][g] += loss
                panel[tag][g].append(dict(loss_pp=loss/(6*18*200), final_pp=final/(6*18*100),
                                          withdraw_pp=withdrawal/(6*18*200)))
    check(topics, "Empty panel")
    return dict(topics=topics, gains=gains, panels=panel, contrasts=estimates(losses, len(topics)))


def verify_raw(rows, raw, weights):
    check(len(raw) == len(rows), "Raw topic count")
    n = 0
    for row, source in zip(rows, raw, strict=True):
        compare(row["topic"], source["topic"], "Raw topic order")
        pools = source["pools"]
        check(len(pools) == 9, "Raw pool count")
        for label in ("graded", "strict"):
            expected = [pool_scores(pool, weights, label == "strict") for pool in pools]
            compare(expected, row[label], f"Raw topic {row['topic']} {label}")
        n += sum(map(len, pools))
    return n


def verify(root=ROOT, raw=None):
    base = Path(root)/"docs/rsi"
    current, study = base/"decision-memory", base/"withdrawal-study"
    old = {k: read(base/"attribution-study"/k) for k in HISTORY}
    check(all(sha256(data).hexdigest() == HISTORY[k] for k, data in old.items()), "Historical input hash")
    replacements = changes(decode(old["decisions.json"])["histories"])
    design = decode(read(current/"dispatch.json"))["design"]
    anchor = design["anchor"]
    check(anchor in BANK, "Unknown anchor")
    weights = [anchor, *design["menu"]]
    compare([w for w in BANK if w == anchor]+[w for w in BANK if w != anchor], weights, "Ranking order")
    keys = checkpoints(decode(read(current/"decisions.json"))["histories"])
    content = read(study/"panel.json")
    rows = decode(content)["rows"]
    check(type(rows) is list and rows, "Empty topic panel")
    docs = None
    if raw is not None:
        docs = verify_raw(rows, decode(read(Path(raw).resolve()))["rows"], weights)
    actual = decode(read(study/"results.json"))
    report = dict(panel_sha256=sha256(content).hexdigest(), topics=len(rows), raw_documents=docs,
                  topic_scores_per_label=len(rows)*len(TAGS)*6, max_abs_error=0., estimates={})
    for label in ("graded", "strict"):
        expected = reconstruct(rows, replacements, keys, label)
        check(set(actual[label]["panels"]) == set(TAGS), "Arm and chain coverage")
        error = compare(expected, actual[label], label)
        report["max_abs_error"] = max(report["max_abs_error"], error)
        report["estimates"][label] = {k: v["pp"] for k, v in expected["contrasts"].items()}
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help="Repository or offline archive root")
    parser.add_argument("--raw", type=Path, help="Also reconstruct pool scores from local numerical ranks")
    args = parser.parse_args()
    print(json.dumps(verify(args.root, args.raw), indent=2, sort_keys=True))
