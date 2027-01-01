"""Read every reported change against its two endpoints. No language-model or article access."""
from collections import Counter
from decimal import Decimal as D
from itertools import product
import sys

from availability import HERE, document, need, pack, read
from verify_access_score import rows

ARMS = ("paired", "displaced", "withheld")
PAIRS = ((1, 2), (2, 3), (3, 4), (4, 5), (1, 5), (3, 5))
CHOICES = ("absent", "retained", "returned", "declined_same", "declined_other")
UNIT = D(16_000_000)
TOLERANCE = D("0.000000000005")


def close(x, y):
    need(x.is_finite() and y.is_finite() and abs(x-y) <= TOLERANCE, "printed costs do not reconcile")


def endpoints(row, order, samples):
    task, arm = row["task"], row["arm"]
    a, b = int(row["from_g"]), int(row["to_g"])
    need((a, b) in PAIRS and arm in ARMS and task in samples)
    return (task, arm, a, b), order[task, arm, a], order[task, arm, b]


def functions(table, order, samples):
    seen, summaries = set(), {}
    for row in table:
        k, earlier, later = endpoints(row, order, samples)
        field = row["metric"]
        need(field in ("A", "D", "J") and (k, field) not in seen)
        seen.add((k, field))
        need(int(row["n"]) == 12*samples[k[0]] and 0 <= int(row["positive_blocks"]) <= 12)
        left, changed, other, right = [D(row["value"+j]) for j in ("00", "10", "01", "11")]
        lo = -1 if field == "A" else 0
        need(all(lo <= x <= 1 for x in (left, changed, other, right)))
        need(left == D(earlier[field]) and right == D(later[field]))
        sign = 1 if field == "A" else -1
        first, second, gain, inter = [D(row[f]) for f in ("first", "second", "gain", "interaction")]
        close(gain, sign*(right-left))
        close(first+second, gain)
        close(inter, sign*(right+left-changed-other))
        close(first, sign*(changed-left)+inter/2)
        close(second, sign*(other-left)+inter/2)
        summaries[k, field] = first, second, inter
    need(len(seen) == len(samples)*len(ARMS)*len(PAIRS)*3)
    for key, field in seen:
        if field != "A":
            continue
        task, arm, a, b = key
        c = D(order[task, arm, a]["C"])-D(order[task, arm, b]["C"])
        x, y, z = summaries[key, "D"]
        u, v, w = summaries[key, "A"]
        close(u, x-c)
        need(y == v and z == w)
    return len(seen)


def offers(table, order, samples):
    seen = set()
    totals, counts = Counter(), Counter()
    for row in table:
        key, a, b = endpoints(row, order, samples)
        group = row["outcome"]
        need(key[2]+1 == key[3] and group in CHOICES and (key, group) not in seen)
        seen.add((key, group))
        n, good, bad, amount = (int(row[k]) for k in ("n", "help", "harm", "gain_units"))
        need(n >= good+bad and min(good, bad) >= 0 and -bad*UNIT <= amount <= good*UNIT)
        if good == 0:
            need(amount <= -bad)
        if bad == 0:
            need(amount >= good)
        if group in ("absent", "declined_same"):
            need(good == bad == amount == 0)
        close(D(row["sum_gain"]), D(amount)/UNIT)
        if n:
            close(D(row["mean_gain"]), D(amount)/(n*UNIT))
        else:
            need(row["mean_gain"] == "")
        close(D(row["contribution"]), D(amount)/(UNIT*12*samples[key[0]]))
        counts[key] += n
        totals[key] += amount
    need(len(seen) == len(samples)*len(ARMS)*4*len(CHOICES))
    for task, arm, j in product(samples, ARMS, range(1, 5)):
        size = samples[task]*12
        need(counts[task, arm, j, j+1] == size)
        delta = D(order[task, arm, j]["E"])-D(order[task, arm, j+1]["E"])
        close(delta, totals[task, arm, j, j+1]/(size*UNIT))
    return len(seen)


def audit(summary, parts):
    stats = document(HERE/"statistics.lock", summary)
    outputs = document(HERE/"contributions.lock", parts)
    need(outputs["scores"] == stats["measured"])
    measured = document(HERE/"measurements.lock", stats["measured"])
    labels = document(HERE/"outcomes.lock", measured["release"])
    frozen = document(HERE/"combinations.lock", outputs["exchanges"])
    need(frozen["verified"] == labels["replayed"] and pack(frozen["pairs"]) == pack(PAIRS))
    expected = [(i, i) for i in range(1, 6)]+[k for i, j in PAIRS for k in ((j, i), (i, j))]
    need(pack(frozen["exchanges"]) == pack(expected))
    need(set(frozen["sources"]) == {"PARTS.md", "access_parts.py", "access_contributions.py",
                                    "test_access_parts.py"})
    for name, key in frozen["sources"].items():
        read(HERE/name, key)
    sizes = {k: v["summary"]["positions"] for k, v in measured["tasks"].items()}
    need(sizes == {"text": 133, "supplements": 82})
    need({k: len(v) for k, v in frozen["records"].items()} == sizes)
    means = list(rows(read(HERE/"means.csv", stats["results"]["means.csv"])))
    positions = {(r["task"], r["arm"], int(r["generation"])): r for r in means}
    need(set(positions) == set(product(sizes, ARMS, range(1, 6))) and len(means) == len(positions))
    x = functions(rows(read(HERE/"function_changes.csv", outputs["functions"])), positions, sizes)
    y = offers(rows(read(HERE/"offer_changes.csv", outputs["offers"])), positions, sizes)
    return x, y


if __name__ == "__main__":
    need(len(sys.argv) in (3, 4) and (len(sys.argv) == 3 or sys.argv[3] == "--paths"))
    print("function and offer rows", audit(sys.argv[1], sys.argv[2]), flush=True)
    if len(sys.argv) == 4:
        sys.path.insert(0, str(HERE.parents[2]/"src"))
        import access_contributions
        proof = document(HERE/"contributions.lock", sys.argv[2])
        access_contributions.run(["--check", proof["exchanges"], proof["scores"]])
