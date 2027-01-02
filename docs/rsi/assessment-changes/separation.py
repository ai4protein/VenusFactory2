"""Pre-outcome diagnostics conditional on the supplied forecast ledger."""
from fractions import Fraction
from hashlib import sha256
import sys

import numpy as np

import editions as e
from editions import HERE, need, read, document
import estimands
import evaluation_gate as gate
import paired_margins as pair
import range_draws as draws
import recompute_intervals
import terminal_cost
import verify_cost

ANALYSIS = "2449d4e15e822da5f450348da9c814cf204f0e6dce6f1cec8ddf2d1ea1fb9445"
METHODS = ("SEPARATION.md", "paired_margins.py", "range_draws.py", "separation.py", "test_separation.py",
           "check_separation.py")
DESTINATION = HERE/"separation.lock"


def comparisons():
    tests = tuple(t for t in estimands.targets() if t.test != "describe")
    need(len(tests) == 50)
    return tests


def effects(record, tests):
    """Compare two score projections for both possible outcomes on this manuscript."""
    result = np.empty((12, len(tests), 2), dtype=np.int64)
    for outcome in range(2):
        table = terminal_cost.frame(record, outcome)
        verify_cost.confirm(record, outcome, table)
        for b in range(12):
            other = recompute_intervals.measures(table, b)
            for j, test in enumerate(tests):
                value = test.numerator(table, b) * (10 // test.divisor)
                need(value == other[test.name])
                result[b, j, outcome] = value
    return result


def read_predictions(path, commitment, tests):
    h, length, i = sha256(), 0, -1
    result = np.empty((12, 230, len(tests), 2), dtype=np.int64)
    for i, (item, line) in enumerate(gate.ledger.stream(path)):
        need(i < 230 and i == item["index"])
        result[:, i] = effects(item, tests)
        length += len(line)
        h.update(line)
    need(length == commitment["bytes"] and h.hexdigest() == commitment["sha256"])
    need(i == 229)
    return result


def enclose(trials, endpoints, test):
    """Bounds for the estimate and each percentile, in rational Brier units."""
    n, x = trials
    alpha = 80 if test == "difference" else 40
    low, high = [draws.interval(x[:, i], n, alpha) for i in range(2)]
    total = len(endpoints) * draws.UNITS
    small = Fraction(sum(map(min, endpoints)), total)
    large = Fraction(sum(map(max, endpoints)), total)
    need(small <= large and low[0] <= high[0] and low[1] <= high[1])
    compare = {"margin":large >= pair.MARGIN and high[0] > 0,
               "preserve":high[0] > -pair.MARGIN, "positive":high[0] > 0}
    result = {"positive":large >= pair.MARGIN and high[0] > 0,
              "negative":small <= -pair.MARGIN and low[1] < 0} if test == "difference" else {
                  "planned":compare[test]}
    return dict(point=list(map(pair.ratio, (small, large))),
                lower=list(map(pair.ratio, (low[0], high[0]))),
                upper=list(map(pair.ratio, (low[1], high[1]))),
                varying=sum(a != b for a, b in endpoints), remaining=result)


def combine(labels, tests, mixtures):
    result = {}
    for name in ("learning", "decisions", "procedure", "credit", "joint"):
        families = (name,) if name != "joint" else ("learning", "decisions", "procedure")
        ruled = [r.name for r in tests if r.family in families and
                 not labels[r.name]["remaining"]["planned"]]
        count = mixtures[name]["impossible"]
        result[name] = dict(single=ruled, pairs=count, excluded=bool(ruled or count))
    possible = []
    for name, side in (("original", "positive"), ("reversed", "negative")):
        if not mixtures[name]["impossible"] and all(
            labels[f"order.J.G{g}"]["remaining"][side] for g in (4, 5)
        ):
            possible.append(name)
    result["order"] = dict(directions=possible, excluded=not possible)
    return result


def calculate(scores, months, tests, replicates=50000):
    need(scores.shape == (12, 230, len(tests), 2) and set(months) == set(range(22)))
    counts, limits = draws.primary(scores, months, replicates)
    draws.verify(scores, months, (counts, limits), replicates)
    vectors = {}
    results = {}
    added = scores.sum(axis=0)
    for j, rule in enumerate(tests):
        choices = added[:, j].tolist()
        vectors[rule.name] = choices
        results[rule.name] = enclose((counts, limits[:, j]), choices, rule.test)
    together = pair.families(tests, vectors, 230 * draws.UNITS)
    return dict(draws=replicates, tests=results, pairs=together,
                exclusions=combine(results, tests, together))


def commitment(key):
    method = document(HERE/"analysis.lock", ANALYSIS)
    need(method["design"] == gate.DESIGN)
    for name, digest in method["analysis"].items():
        read(e.ROOT/name, digest)
    sealed = gate.certified(key)
    rows, _, _, _, months, _ = gate.released(sealed["observations"])
    projection = sealed["projection"]
    need(gate.ledger.receipt(rows) == projection["writing"])
    tests = comparisons()
    scores = read_predictions(gate.files()[1], projection, tests)
    results = calculate(scores, months, tests)
    return dict(replay=key, analysis=ANALYSIS, scripts=e.ledger(HERE/name for name in METHODS),
                predictions=projection["sha256"], **results)


if __name__ == "__main__":
    need(__debug__ and len(sys.argv) == 3 and sys.argv[1] in ("--record", "--check"))
    sys.addaudithook(e.offline)
    new = sys.argv[1] == "--record"
    if new:
        gate.ensure_closed(4)
        need(not DESTINATION.exists())
    key = gate.plan.schedule.digest(sys.argv[2])
    completed = commitment(key)
    if new:
        gate.ensure_closed(4)
    print("separation", gate.plan.save(DESTINATION, completed, new))
