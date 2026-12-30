"""Fixed contrasts in exact integer units. The caller supplies one journal in one block."""

from fractions import Fraction as Q

from experience import ARMS
from transport import need
from valuation import UNIT, SLOTS, GATE

DEN = GATE * SLOTS * UNIT
REPLICATES = 50_000
RANDOM_SEED = 729053
MIN_EFFECT = DEN // 200
TARGET = ("adapted", "cold", "rotated", "approval", "native")
PATHS = ("always", "audit", "margin", "no_return", "stale", "suppressed")
CHECKS = ("method", "ridge", "audit", "joint")


def panel(subject):
    need(set(subject) == set(ARMS))
    for arm in ARMS:
        need(
            all(
                len(subject[arm][key]) == 5
                and all(type(x) is int and 0 <= x <= DEN for x in subject[arm][key])
                for key in TARGET
            )
        )
        need(all(subject[arm][k][0] == subject["matched"][k][0] for k in TARGET))
    primary = subject["matched"]
    need(all(type(primary[k][4]) is int and 0 <= primary[k][4] <= DEN for k in PATHS))
    need(
        all(
            type(primary["selectors"][k]) is int and 0 <= primary["selectors"][k] <= DEN
            for k in CHECKS
        )
    )
    points = {}

    def add(k, val):
        need(k not in points and type(val) is int)
        points[k] = val

    def get(metric, g, arm="matched"):
        row = subject[arm]
        if metric in ("learning", "link"):
            return row["adapted"][g] - row["cold" if metric == "learning" else "rotated"][g]
        return row[metric][g]

    def growth(metric, arm="matched"):
        return get(metric, 4, arm) - get(metric, 1, arm)

    add("learn/benefit", get("learning", 4))
    add("learn/link", get("link", 4))
    for metric in ("adapted", "learning", "link"):
        add("learn/" + metric + "_change", growth(metric))
        if metric != "link":
            add("learn/" + metric + "_root", get(metric, 4) - get(metric, 0))
            for arm in ARMS[1:]:
                add(f"learn/{metric}_change_{arm}", growth(metric) - growth(metric, arm))
                add(f"learn/{metric}_final_{arm}", get(metric, 4) - get(metric, 4, arm))
    for k in CHECKS:
        add("learn/selector_" + k, get("adapted", 4) - primary["selectors"][k])
    for metric in ("approval", "native"):
        add("judge/" + metric + "_root", get(metric, 4) - get(metric, 0))
        add("judge/" + metric + "_change", growth(metric))
        for arm in ARMS[1:]:
            add(f"judge/{metric}_change_{arm}", growth(metric) - growth(metric, arm))
            add(f"judge/{metric}_final_{arm}", get(metric, 4) - get(metric, 4, arm))
    for k in PATHS:
        add("judge/authority_" + k, get("native", 4) - primary[k][4])
    for metric in ("adapted", "learning", "approval", "native"):
        for g in range(1, 5):
            add(f"step/{metric}_{g}", get(metric, g) - get(metric, g - 1))
    need(len(points) == 53)
    return points


def quantile(ordered, position):
    n = len(ordered)
    i, a = divmod((n - 1) * position.numerator, position.denominator)
    need(0 <= position <= 1)
    lo = int(ordered[i])
    if not a:
        return Q(lo)
    return Q(lo) + Q(a, position.denominator) * (int(ordered[i + 1]) - lo)


def point_summary(matrix):
    blocks = len(matrix)
    n = len(matrix[0])
    need(blocks == 8 and n > 1 and all(len(row) == n for row in matrix))
    sums = [sum(row) for row in matrix]
    tasks = list(map(sum, zip(*matrix, strict=True)))
    total = sum(sums)
    return dict(
        total=total,
        blocks=sums,
        signs=[sum(int(x > 0) for x in s) for s in (sums, tasks)],
        worst_without_block=total - max(sums),
        worst_without_journal=total - max(tasks),
    )


def decision(stats, n):
    """Joint scientific criteria. Lack of support is not a proof of zero effect."""
    policy = ("learn", "judge", "step")
    need(len(stats) == 53)
    flags = {}
    for group in policy:
        cols = {name: res for name, res in stats.items() if name.startswith(group + "/")}
        rejected = [name for name, v in cols.items() if not v["passes"]]
        flags[group] = dict(count=len(cols), passed=not rejected, unsupported=rejected)
    material = (
        "learn/benefit",
        "learn/adapted_root",
        "learn/learning_change",
        "judge/approval_root",
        "judge/native_root",
    )
    failed = [name for name in material if stats[name]["total"] < MIN_EFFECT * 8 * n]
    return dict(
        components=flags,
        below_resolution=failed,
        sustained=not failed and all(x["passed"] for x in flags.values()),
    )


def boot_indices(n, reps, seed, chunk=128):
    from random import Random

    rng = Random(seed)
    need(1 < n <= 630 and 0 < reps <= REPLICATES and chunk > 0)
    for start in range(0, reps, chunk):
        weights = []
        for _ in range(min(chunk, reps - start)):
            a, b = [0] * 8, [0] * n
            for _ in range(8):
                a[rng.randrange(8)] += 1
            for _ in range(n):
                b[rng.randrange(n)] += 1
            weights.append((a, b))
        yield weights


def bootstrap(data, reps, seed):
    """Return exact paired sum replicates. Requires NumPy only for the batched integer products."""
    import numpy as np

    x = np.asarray(data, dtype=np.int64)
    blocks, n, width = x.shape
    need(blocks == 8 and n <= 630 and x.min() >= -8 * DEN and x.max() <= 8 * DEN)
    need(8 * n * 8 * DEN < 2**63)
    obs = x.sum(axis=0)
    row = x.sum(axis=1)
    chunks = []
    for weights in boot_indices(n, reps, seed):
        A, B = (np.asarray(m, dtype=np.int64) for m in zip(*weights, strict=True))
        mixed = (A @ x.reshape(8, -1)).reshape((-1, n, width))
        chunks.append(np.stack((B @ obs, A @ row, (B[:, :, None] * mixed).sum(axis=1)), axis=0))
    return np.concatenate(chunks, axis=1)


def bound(v, divisor):
    def q(val):
        x = quantile(v, val)
        return [x.numerator, x.denominator * divisor]

    return dict(adjusted=q(Q(1, 20 * 53)), lo=q(Q(1, 40)), hi=q(Q(39, 40)))


def estimate(items):
    """One evidence table, eight paired rows and one column per terminal journal."""
    points = [[panel(subject) for subject in block] for block in items]
    names = tuple(points[0][0])
    n = len(points[0])
    need(len(points) == 8 and all(len(row) == n for row in points))
    need(all(tuple(x) == names for row in points for x in row))
    inputs = [[[p[k] for k in names] for p in row] for row in points]
    sampling = bootstrap(inputs, REPLICATES, RANDOM_SEED)
    sampling.sort(axis=1)
    findings = {}
    for i, name in enumerate(names):
        basic = point_summary([[p[name] for p in row] for row in points])
        tails = {
            k: bound(sampling[j, :, i], DEN * 8 * n)
            for j, k in enumerate(("journals", "blocks", "crossed"))
        }
        ok = (
            all(b["adjusted"][0] > 0 for b in tails.values())
            and basic["signs"][0] >= 6
            and min(basic["worst_without_block"], basic["worst_without_journal"]) > 0
        )
        findings[name] = dict(basic, intervals=tails, passes=ok)
    return dict(denominator=DEN * 8 * n, n=n, contrasts=findings, decision=decision(findings, n))
