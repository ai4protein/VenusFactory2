"""Assess the precommitted exchanges, retaining every journal and every authoring block."""
from collections import Counter, defaultdict
from fractions import Fraction
import sys

from availability import HERE, document, need, pack, put, read, sha
import access_parts as design
import access_score as cost
from access_actions import report
import verify_access_score as source

TOTAL = HERE / "contributions.lock"
OUTPUT = HERE / "function_changes.csv"
OFFERS = HERE / "offer_changes.csv"
AXES = ("task", "arm", "from_g", "to_g")
FUNCTIONS = (*AXES, "metric", "n", "value00", "value10", "value01", "value11",
             "first", "second", "gain", "interaction", "positive_blocks")
SEQUENCE = (*AXES, "outcome", "n", "help", "harm", "gain_units", "sum_gain", "mean_gain", "contribution")


def quotient(v, size):
    return format(float(Fraction(v, size*cost.SCALE)), ".12f")


def factors(cells, *, higher):
    """Twice each contribution, in integer score units. Contributions average the two orders."""
    need(type(higher) is bool)
    a, b, c, d = cells if not higher else [-x for x in cells]
    first = a-b+c-d
    second = a-c+b-d
    interaction = c-d-(a-b)
    need(first+second == 2*(a-d))
    return first, second, a-d, interaction


def table(blob, number):
    cells = {}
    for row in source.rows(blob):
        key = (int(row["journal"]), int(row["block"]), row["arm"], int(row["generation"]))
        need(key not in cells)
        cells[key] = {k: int(row[k]) for k in ("A", "C", "D", "E", "J")}
    need(len(cells) == 180*number)
    return cells


def step_scores(row, earlier, future, expected):
    block, arm, cold, grid, active = row
    costs = {}
    for (a, b), (direct, advice) in zip(design.GRID, grid, strict=True):
        d = 4*cost.cost(direct, future)
        c = 4*cost.cost(cold[a-1], future)
        j = sum(r.realized for r in cost.follow(advice, earlier, future))
        costs[a, b] = dict(D=d, J=j, A=c-d)
        if a == b:
            e = 4*cost.follow(active[a-1], earlier, future)[-1].realized
            need(dict(costs[a, b], C=c, E=e) == expected[a], "checkpoint vs observed primary cell")
    changes, cases = {}, {}
    for start, end in design.PAIRS:
        combined = [costs[start, start], costs[end, start], costs[start, end], costs[end, end]]
        for metric in ("D", "A", "J"):
            values = [cell[metric] for cell in combined]
            gains = factors(values, higher=metric == "A")
            changes[start, end, metric] = (*values, *gains)
        d, a = [changes[start, end, metric] for metric in ("D", "A")]
        difference = expected[start]["C"]-expected[end]["C"]
        need(a[4] == d[4]-2*difference and a[5] == d[5] and a[7] == d[7])
        if end == start+1:
            label = design.label(active[start-1], active[end-1], start)
            delta = expected[start]["E"]-expected[end]["E"]
            if label in ("absent", "declined_same"):
                need(delta == 0)
            cases[start, end] = (label, delta)
    need(sum(d for _, d in cases.values()) == expected[1]["E"]-expected[5]["E"])
    return changes, cases


def summarize(name, examples, labels, programs, reference, hashes, cells):
    groups = len(examples)
    values, offers = defaultdict(list), defaultdict(list)
    seen = set()
    for i, (row, truth, signed) in enumerate(zip(examples, labels, hashes, strict=True)):
        records = design.replica(reference, row, i, programs)
        need(sha(pack(records)) == signed, "unrecognized exchanges")
        for item in records:
            block, arm = item[:2]
            need((i, block, arm) not in seen)
            seen.add((i, block, arm))
            expected = {g: cells[i, block, arm, g] for g in range(1, 6)}
            changes, cases = step_scores(item, row["known"], truth, expected)
            for k, counts in changes.items():
                values[(arm, *k)].append((block, counts))
            for (a, b), (key, gain) in cases.items():
                offers[arm, a, b, key].append(gain)
        if (i+1) % 25 == 0 or i+1 == groups:
            print("matched primary costs", name, i+1, groups, flush=True)
    need(len(seen) == groups*36 and len(values) == 54)
    function_rows, offer_rows = [], []
    n = 12*groups
    for axis, items in sorted(values.items()):
        need(len(items) == n)
        totals = [sum(column) for column in zip(*(v for _, v in items), strict=True)]
        need(tuple(totals[4:]) == factors(totals[:4], higher=axis[-1] == "A"))
        blocks = Counter()
        for block, v in items:
            blocks[block] += v[6]
        need(len(blocks) == 12)
        estimates = [quotient(t, n*(2 if j in (4, 5) else 1)) for j, t in enumerate(totals)]
        function_rows.append((name, *axis, n, *estimates, sum(v > 0 for v in blocks.values())))
    for arm in design.w.ARMS:
        for g in range(1, 5):
            subtotal, count = 0, 0
            for label in design.OFFERS:
                x = offers[arm, g, g+1, label]
                size, total = len(x), sum(x)
                subtotal += total
                count += size
                offer_rows.append((name, arm, g, g+1, label, size, sum(v > 0 for v in x),
                                   sum(v < 0 for v in x), total, quotient(total, 1),
                                   quotient(total, size) if size else "", quotient(total, n)))
            agree = sum(cells[i, b, arm, g]["E"]-cells[i, b, arm, g+1]["E"]
                        for i in range(groups) for b in range(12))
            need(subtotal == agree and count == n)
    return function_rows, offer_rows


def run(args):
    need(len(args) == 3 and args[0] in ("--record", "--check"))
    save = args[0] == "--record"
    if save:
        need(not any(p.exists() for p in (TOTAL, OUTPUT, OFFERS)))
    protocol = document(design.LOCK, args[1])
    need(protocol["sources"] == design.revision())
    need(pack(protocol["pairs"]) == pack(design.PAIRS) and pack(protocol["exchanges"]) == pack(design.GRID))
    measured, sample, targets, rows, _, _ = source.evidence(args[2])
    need(document(HERE/"outcomes.lock", measured["release"])["replayed"] == protocol["verified"])
    programs = design.alternate.programs(rows)
    changes, cases = [], []
    for task in design.inputs.TASKS:
        observations = sample["tasks"][task]
        blob = read(HERE/f"cells_{task}.csv", measured["tasks"][task]["files"]["cells"])
        x, y = summarize(task, observations, targets[task], programs, sample["references"][task],
                         protocol["records"][task], table(blob, len(observations)))
        changes.extend(x)
        cases.extend(y)
    need(len(changes) == 108 and len(cases) == 120)
    proof = dict(exchanges=args[1], scores=args[2], functions=put(OUTPUT, report(FUNCTIONS, changes), save),
                 offers=put(OFFERS, report(SEQUENCE, cases), save))
    print("contributions", put(TOTAL, pack(proof), save))


if __name__ == "__main__":
    run(sys.argv[1:])
