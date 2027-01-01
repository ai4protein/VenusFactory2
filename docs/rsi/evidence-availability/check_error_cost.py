"""Check the preceding-event denominators against the original action tables."""
from collections import Counter
from fractions import Fraction
from itertools import product
import sys

from availability import HERE, document, need, read
from verify_access_score import rows

ARM = ("paired", "displaced", "withheld")
FAULTS = ("wrong_install", "wrong_return", "false_refusal", "missed_return")
KINDS = ("good_install", "good_return", "avoided_install", "avoided_return", *FAULTS)
DIM = ("task", "arm", "generation", "review", "sample", "previous", "mask")
NAMES = ("n dual journals blocks credit_changed decision_changed help harm tie ordinary_cost masked_cost gain_units").split()
UNIT = 4_000_000


def exposures(actions):
    totals = Counter()
    for task, blob in actions.items():
        seen = set()
        for row in rows(blob):
            mode = row["version"]
            t = int(row["turn"])
            if mode not in ("active", "common") or t not in (1, 2, 3):
                continue
            key = task, row["arm"], int(row["generation"]), mode
            need((key, t) not in seen)
            seen.add((key, t))
            for k in FAULTS:
                totals[key, k] += int(row[k])
            for action in ("install", "return", "keep"):
                totals[key, action] += int(row[action])
        need(len(seen) == 90)
    return totals


def check(table, actions, sizes):
    need(set(actions) == set(sizes))
    controls = exposures(actions)
    data = {}
    for row in rows(table):
        need(set(row) == {*DIM, *NAMES, "mean_gain"})
        task, a, g, review, scope, code, mask = [row[f] for f in DIM]
        key = task, a, int(g), review, scope, code, mask
        need(key not in data and task in sizes)
        d = {k: int(row[k]) for k in NAMES}
        data[key] = d
        n = d["n"]
        need(0 <= d["decision_changed"] <= d["credit_changed"] <= n and 0 <= d["dual"] <= n)
        need(0 <= d["blocks"] <= min(12, n) and 0 <= d["journals"] <= min(sizes[task], n))
        need(n <= 3*d["journals"]*d["blocks"])
        need(all(d[c] >= 0 for c in ("help", "harm", "tie")))
        need(d["help"]+d["harm"]+d["tie"] == d["decision_changed"])
        actual, changed = d["ordinary_cost"], d["masked_cost"]
        need(0 <= actual <= UNIT*n and 0 <= changed <= UNIT*n)
        need(changed-actual == d["gain_units"] and -d["harm"]*UNIT <= changed-actual <= d["help"]*UNIT)
        if n:
            gain = Fraction(changed-actual, UNIT*n)
            need(abs(gain-Fraction(row["mean_gain"])) < Fraction(51, 10**14))
        else:
            need(not row["mean_gain"])
        if mask == "error" and code not in FAULTS:
            need(not d["credit_changed"])
    strata = [(g, k, "all") for g, k in product(range(1, 6), ("active", "common"))]
    strata.extend((g, "common", "matched") for g in (1, 3, 5))
    need(len(data) == len(sizes)*624)
    for task, arm, (g, rev, sub) in product(sizes, ARM, strata):
        group = task, arm, g, rev
        result, dual = {}, 0
        for name in KINDS:
            key = group+(sub, name)
            need(key+("error",) in data and key+("outcome",) in data)
            left, right = [data[key+(k,)] for k in ("error", "outcome")]
            need(all(left[k] == right[k] for k in ("n", "dual", "blocks", "journals", "ordinary_cost")))
            total = left["n"]
            if sub == "all" and name in FAULTS:
                need(total == controls[group, name])
            if sub == "matched":
                base = data[group+("all", name, "error")]
                first = data[task, arm, 1, rev, sub, name, "error"]
                need(all(first[k] == left[k] <= base[k] for k in ("n", "dual", "blocks", "journals")))
            dual += left["dual"]
            result[name] = total
        need(dual % 2 == 0)
        need(result["good_install"]+result["wrong_install"] <= controls[group, "install"])
        need(result["good_return"]+result["wrong_return"] <= controls[group, "return"])
        kept = sum(result[k] for k in ("false_refusal", "missed_return", "avoided_install", "avoided_return"))
        need(0 <= dual <= kept and kept-dual//2 <= controls[group, "keep"])
    return len(data)


def audit(key, original):
    proof = document(HERE/"credit_costs.lock", key)
    need(proof["measured"] == original)
    decisions = document(HERE/"credit.lock", proof["choices"])
    measurements = document(HERE/"measurements.lock", original)
    need(document(HERE/"outcomes.lock", measurements["release"])["replayed"] == decisions["verified"])
    expected = {"ERRORS.md", "access_error_memory.py", "verify_error_memory.py", "access_error_cost.py",
                "check_error_cost.py", "test_error_memory.py"}
    need(set(decisions["sources"]) == expected)
    for name, digest in decisions["sources"].items():
        read(HERE/name, digest)
    sizes = {task: d["summary"]["positions"] for task, d in measurements["tasks"].items()}
    need(sizes == {"text": 133, "supplements": 82})
    need({k: len(v) for k, v in decisions["records"].items()} == sizes)
    matched = {k: read(HERE/("actions_"+k+".csv"), v["files"]["actions"])
               for k, v in measurements["tasks"].items()}
    return check(read(HERE/"credit_costs.csv", proof["table"]), matched, sizes)


if __name__ == "__main__":
    need(len(sys.argv) in (3, 4) and (len(sys.argv) == 3 or sys.argv[3] == "--paths"))
    print("verified next-decision comparisons", audit(sys.argv[1], sys.argv[2]), flush=True)
    if len(sys.argv) == 4:
        import access_error_cost
        item = document(HERE/"credit_costs.lock", sys.argv[1])
        access_error_cost.run(["--check", item["choices"], item["measured"]])
