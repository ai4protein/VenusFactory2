"""Public analysis of spending and loss. Takes only the statistics and usage digests."""
import sys

import numpy as np

import editions as e
from editions import HERE, need
import budget_paths as path
import crossed_intervals as ci
import evaluation_gate as gate
import monthly
import public_scores
import readback
import recompute_intervals as second


PLAN = "d6a83e004f6a499106d3fa3ae094a6da766b7c24fa14de22a1811a8a8896a9e5"
FILES = ("budget_curve.csv", "budget_gains.csv")
CODE = ("TOKEN_BUDGETS.md", "budget_paths.py", "budget_report.py", "test_budgets.py")
CURVE = ("counter", "from_tokens", "through_tokens", "arm", "G1", "G2", "G3", "G4", "G5",
         "sum_used", *path.SCORES)
GAINS = ("counter", "horizon", "reference", "score", "improvement", "lower95", "upper95",
         "positive_blocks", "positive_budgets", "tied_budgets", "negative_budgets")


def intervals(grid, sizes, span, draws):
    """Resample weighted integer cells, using both multiplicities and literal indices."""
    n, m = monthly.WRITERS, monthly.MONTHS
    need(len(sizes) == m and min(sizes) > 0 and sum(sizes) == 230 and span >= 1 and draws >= 2)
    bound = max(abs(x) for block in grid for cell in block for x in cell)
    # Bound every intermediate sum, even if the same block and month occur throughout.
    need(n*m*max(bound, max(sizes)*span*ci.UNIT) < 2**63, "budget arithmetic overflow")
    sample = np.array(grid, dtype=np.int64)
    need(sample.shape == (n, m, len(path.INDEX)))
    totals = np.array(sizes, dtype=np.int64)
    authors, periods = ci.plans(draws, False)
    out = np.empty((draws, len(path.INDEX)), dtype=np.float64)
    for start in range(0, draws, ci.CHUNK):
        part = slice(start, start+ci.CHUNK)
        weights = authors[part, :, None] * periods[part, None, :]
        denom = (periods[part] @ totals) * n * span * ci.UNIT
        out[part] = (weights.reshape(-1, n*m) @ sample.reshape(n*m, -1)) / denom[:, None]
    # The original independent implementation takes inputs in tenths of millionths.
    other = second.direct(sample, totals, draws, False) * (10.0/span)
    need(np.allclose(out, other, rtol=0, atol=1e-13))
    result = []
    for i in range(len(path.INDEX)):
        ends = ci.interval(out[:, i], 95)
        need(all(second.agree(u, v) for u, v in zip(ends, second.limits(other[:, i], False), strict=True)))
        result.append(public_scores.stable(ends))
    return result


def summary(rows, data, sizes, original, *, draws=ci.DRAWS):
    months = [data[str(i)] for i in range(monthly.MONTHS)]
    need(sizes == [m["fixed"]["n"] for m in months])
    total = monthly.total(months)
    scale = monthly.WRITERS * sum(sizes) * ci.UNIT
    curves, gains, record = [], [], {}
    for unit in path.COUNTERS:
        ledger, missing = path.costs(rows, unit)
        if missing:
            record[unit] = {"missing": missing}
            continue
        points, areas, durations = path.trace(ledger, total)
        horizon = max(t[-1] for t in ledger.values())
        span = horizon + 1
        record[unit] = dict(missing=0, horizon=horizon, first_complete=min(t[-1] for t in ledger.values()),
                            intervals=len(points)//len(path.ARMS))
        for low, high, arm, state in points:
            scores = [public_scores.stable(state.scores[k]/scale) for k in path.SCORES]
            if high == horizon:
                need(low == horizon)
                need(scores == [original[arm+".G5"]["scores"][k] for k in path.SCORES])
            curves.append([unit, low, high, arm, *state.generations, state.used, *scores])
        grid = path.integrate(ledger, months, horizon)
        endpoints = intervals(grid, sizes, span, draws)
        for i, (ref, k) in enumerate(path.INDEX):
            blocks = [sum(m[i] for m in part) for part in grid]
            signs = durations[ref, k]
            need(sum(blocks) == areas[ref, k] and sum(signs.values()) == span)
            estimate = public_scores.stable(sum(blocks)/(scale*span))
            gains.append([unit, horizon, ref, k, estimate, *endpoints[i], sum(v > 0 for v in blocks),
                          signs[1], signs[0], signs[-1]])
    return (public_scores.csv_bytes(CURVE, curves), public_scores.csv_bytes(GAINS, gains)), record


def release(statistics, usage, create):
    e.read(HERE/"TOKEN_BUDGETS.md", PLAN)
    proof = HERE/"budget.lock"
    if create:
        for p in (proof, *(HERE/f for f in FILES)):
            need(not p.exists() and not p.is_symlink(), "earlier comparison")
    sample, _, _ = readback.receipts(statistics, usage)
    sealed = e.document(HERE/"statistics.lock", statistics)
    data = monthly.parse(e.read(HERE/"cells.csv", sealed["files"]["cells.csv"]))
    table = e.document(HERE/"trajectories.json", sealed["files"]["trajectories.json"])
    sizes = monthly.validate(data, sample)
    submissions = gate.accepted(e.document(HERE/"usage.json", usage)["final"])
    values, counters = summary(submissions, data, sizes, table, draws=ci.DRAWS)
    receipt = dict(statistics=statistics, usage=usage, draws=ci.DRAWS, counters=counters,
                   scripts=e.ledger(HERE/f for f in CODE), files={})
    for f, value in zip(FILES, values, strict=True):
        if create:
            e.put(HERE/f, value)
        need(e.read(HERE/f) == value)
        receipt["files"][f] = e.sha(value)
    return gate.plan.save(proof, receipt, create)


if __name__ == "__main__":
    need(__debug__ and len(sys.argv) == 4 and sys.argv[1] in ("--record", "--check"))
    sys.addaudithook(e.offline)
    keys = [gate.plan.schedule.digest(x) for x in sys.argv[2:]]
    print("budgets", release(*keys, sys.argv[1] == "--record"))
