"""Read the independently replayed forecasts without access to evaluation dates."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from source import AREA, SUBJECTS, read, require
from study_runtime import editions as e
import alert_aggregate as aggregate
import alert_contrasts as plan
import alert_evaluate as evaluation
import alert_protocol as protocol
import routing


LOCK = AREA/"possible.lock"
FILES = ("POSSIBLE.md", "possible.py", "test_possible.py")
CUTOFF = 2000  # point threshold in millionths
BLOCKS = tuple(range(9))


def margins():
    criteria = [v for v in plan.contrasts() if v.rule == "margin"]
    require(plan.MARGIN == CUTOFF/plan.UNITS and routing.BLOCKS == len(BLOCKS))
    require(Counter(v.family for v in criteria) ==
            dict(RQ3=12, RQ4=8, credit=2, fixed=9, succession=19))
    for v in criteria:
        require(sorted(w for _, _, _, w in v.terms) == [-1, 1] and v.scale == plan.UNITS)
    return criteria


def values(row, term, block):
    key, g, arm, _ = term
    if arm == "fixed":
        source = row["fixed"] if key in row["fixed"] else row["comparison"]
        return (source[key],)
    case = aggregate.case(block, arm, g)
    p = row["programs"][case]["forecasts"]
    if key in ("A", "T"):
        return (p["C" if key == "A" else "K"], p["D"])
    return (p[key],)


def coefficients(row, contrast):
    """Sum constant and linear terms before choosing one outcome for this paper."""
    subtract, add = sorted(contrast.terms, key=lambda t: t[3])
    intercept, slope, equal = 0, 0, 0
    for b in BLOCKS:
        pos, neg = values(row, add, b), values(row, subtract, b)
        equal += pos == neg
        for i, (p, q) in enumerate(zip(pos, neg, strict=True)):
            sign = 1 if i == 0 else -1
            intercept += sign*(p-q)*(p+q)
            slope -= sign*2000*(p-q)
    return intercept, slope, equal


def increment(summary, zero, one, constant, change, equal):
    require((zero, one) == (constant, constant+change))
    summary["lower"] += min(zero, one)
    summary["upper"] += max(zero, one)
    summary["unchanged"] += int(zero == one)
    summary["zero"] += int(zero == one == 0)
    summary["equal_pairs"] += equal
    summary["base"] += constant
    summary["down"] += min(0, change)
    summary["up"] += max(0, change)


def enough(upper, n):
    return upper >= CUTOFF*n*len(BLOCKS)


def compute(rows, limits):
    checks = margins()
    counts = Counter()
    totals = {key: {v.name: Counter() for v in checks} for key in SUBJECTS}
    for row in rows:
        key = row["subject"]
        require(key in SUBJECTS and row["index"] == counts[key])
        counts[key] += 1
        first, second = (aggregate.grade(row, y) for y in (0, 1))
        for c in checks:
            zero = sum(c.sums(first, i) for i in BLOCKS)
            one = sum(c.sums(second, i) for i in BLOCKS)
            increment(totals[key][c.name], zero, one, *coefficients(row, c))
    require(counts == limits and all(counts[f] > 0 for f in SUBJECTS))
    for field, table in totals.items():
        for name, group in table.items():
            require(group["lower"] == group["base"]+group["down"])
            require(group["upper"] == group["base"]+group["up"])
            item = {k: group[k] for k in ("lower", "upper", "unchanged", "zero", "equal_pairs")}
            n = counts[field]
            table[name] = dict(**item, targets=n, denominator=n*len(BLOCKS)*plan.UNITS,
                               attainable=enough(item["upper"], n))
    return totals


def forecasts(path, projection):
    check = sha256()
    length = 0
    for row, raw in evaluation.ledger.previous.stream(path):
        check.update(raw)
        length += len(raw)
        yield row
    require(length == projection["bytes"] and check.hexdigest() == projection["digest"])


def bind(token, create):
    root = protocol.home()
    fence = evaluation.Boundary(root, "replay")
    sys.addaudithook(fence)
    require(root/"targets.local" not in fence.files and not fence.can_score)
    require(not evaluation.SCORED.exists())
    binding, _, projection = evaluation.certified(token)
    data = compute(forecasts(root/"forecasts.jsonl", projection), binding["targets"])
    record = dict(replay=token, sources=e.ledger(AREA/f for f in FILES), fields=data)
    return protocol.save(LOCK, record, create)


def verify(pin, outcome_pin):
    """Compare the observed integer sums with the pre-scoring bounds."""
    info = read(LOCK, pin)
    require(info["sources"] == e.ledger(AREA/f for f in FILES))
    outcome = read(evaluation.SCORED, outcome_pin)
    require(info["replay"] == outcome["replay"] and set(info["fields"]) == set(SUBJECTS))
    files = evaluation.paths()
    tests = {v.name: v for v in margins()}
    for field, table in info["fields"].items():
        paths = [files[field, p] for p in ("months", "changes")]
        series = aggregate.parse(field, *(e.read(p, outcome["statistics"][p.name]) for p in paths))
        totals, _ = aggregate.total(series)
        n = totals["fixed"]["n"]
        require(table.keys() == tests.keys())
        for name, item in table.items():
            value = sum(tests[name].sums(totals, b) for b in BLOCKS)
            require(item["lower"] <= value <= item["upper"])
            require(item["targets"] == n and item["denominator"] == n*len(BLOCKS)*plan.UNITS)
            require(0 <= item["zero"] <= item["unchanged"] <= n)
            require(0 <= item["equal_pairs"] <= n*len(BLOCKS))
            require(item["attainable"] is enough(item["upper"], n))
    return info["fields"]


if __name__ == "__main__":
    require(len(sys.argv) == 3 and sys.argv[1] in ("--record", "--check"))
    print("possible", bind(routing.digest(sys.argv[2]), sys.argv[1] == "--record"))
