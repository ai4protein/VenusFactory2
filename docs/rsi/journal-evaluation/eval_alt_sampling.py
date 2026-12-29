"""Independent paired resampling check, including ranks in the extreme tails."""

from fractions import Fraction as F
from random import Random

from eval_alt_ranks import D, require, identical
from eval_alt_values import FORCED


def replicates(matrix, draws):
    """Run the same sampling specification using histogram counts and explicit contraction."""
    import numpy as np

    rng = Random(729053)
    x = np.array(matrix, dtype=np.int64)
    r, c, names = x.shape
    require(r == 8 and 1 < c <= 630 and draws in range(1, 50001), "panel size")
    require((np.abs(x) <= 8 * D).all() and r * c * 8 * D < 2**63, "integer products")
    result = np.empty((3, names, draws), np.int64)
    for start in range(0, draws, 257):
        end = min(draws, start + 257)
        h, w = [], []
        for t in range(start, end):
            h.append(np.bincount([rng.randint(0, 7) for _ in range(r)], minlength=r))
            w.append(np.bincount([rng.randint(0, c - 1) for _ in range(c)], minlength=c))
        H, W = np.array(h, dtype=np.int64), np.array(w, dtype=np.int64)
        result[0, :, start:end] = np.einsum("pj,jk->kp", W, x.sum(0), optimize=False)
        result[1, :, start:end] = np.einsum("pi,ik->kp", H, x.sum(1), optimize=False)
        result[2, :, start:end] = np.einsum("pi,ijk,pj->kp", H, x, W, optimize=False)
    result.sort(axis=2)
    return result


def endpoints(sums, denominator):
    def at(p):
        x = (len(sums) - 1) * p
        i = int(x)
        high = min(i + 1, len(sums) - 1)
        ref = (1 - x + i) * int(sums[i]) + (x - i) * int(sums[high])
        return [ref.numerator, denominator * ref.denominator]

    return dict(adjusted=at(F(1, 1140)), lo=at(F(1, 40)), hi=at(F(39, 40)))


def conclusion(table, n):
    base = {}
    for family, size in (("judge", 18), ("step", 16), ("learn", 19)):
        keys = [key for key in table if key.partition("/")[0] == family]
        require(len(keys) == size, "registered family")
        failed = [key for key in keys if not table[key]["passes"]]
        base[family] = dict(count=size, passed=not failed, unsupported=sorted(failed))
    rules = (
        "learn/benefit",
        "learn/adapted_root",
        "learn/learning_change",
        "judge/approval_root",
        "judge/native_root",
    )
    missing = [k for k in rules if table[k]["total"] * 200 < D * 8 * n]
    valid = not missing and all(g["passed"] for g in base.values())
    initial = dict(components=base, below_resolution=missing, sustained=valid)
    handoff = total = None
    if len(table) == 57:
        failures = [key for key in FORCED if not table[key]["passes"]]
        flags = {k: table[k]["total"] * 200 >= 3 * D * 8 * n for k in (FORCED[0], FORCED[-1])}
        handoff = dict(unsupported=failures, reaches_resolution=flags)
        total = valid and not failures
    return dict(base=initial, handoff=handoff, joint=total)


def verify(points, scope, report, draws=50000):
    """Recalculate each endpoint, sign, deletion and decision from exact integer differences."""
    names = sorted(points[0][0])
    n = len(points[0])
    require(scope in (4, 5) and len(names) == (53 if scope == 4 else 57), "contrast width")
    require(len(points) == 8 and all(len(row) == n for row in points), "paired shape")
    require(all(sorted(v) == names for row in points for v in row), "no missing contrasts")
    raw = [[[v[key] for key in names] for v in row] for row in points]
    samples = replicates(raw, draws)
    effects = {}
    diagnostics = {}
    for i, key in enumerate(names):
        rows = [[item[key] for item in row] for row in points]
        journals = [sum(v) for v in zip(*rows, strict=True)]
        blocks = list(map(sum, rows))
        total = sum(journals)
        require(total == sum(blocks), "paired sum")
        rows_out = [sum(v for j, v in enumerate(blocks) if j != b) for b in range(8)]
        cols_out = [total - x for x in journals]
        denom = D * 8 * n * (3 if key in FORCED else 1)
        intervals = {
            name: endpoints(samples[k, i], denom)
            for k, name in enumerate(("journals", "blocks", "crossed"))
        }
        signs = [len([q for q in pool if q > 0]) for pool in (blocks, journals)]
        ok = (
            signs[0] >= 6
            and all(y > 0 for y in rows_out + cols_out)
            and all(obj["adjusted"][0] > 0 for obj in intervals.values())
        )
        effects[key] = dict(
            denominator=denom,
            total=total,
            blocks=blocks,
            signs=signs,
            worst_without_block=min(rows_out),
            worst_without_journal=min(cols_out),
            intervals=intervals,
            passes=ok,
        )
        diagnostics[key] = dict(
            zero_blocks=blocks.count(0),
            zero_journals=journals.count(0),
            journal_sums=journals,
            without_block=rows_out,
            without_journal=cols_out,
            block_denominator=denom // 8,
            journal_denominator=denom // n,
            drop_block_denominator=7 * denom // 8,
            drop_journal_denominator=(n - 1) * denom // n,
        )
    expected = dict(
        family=57,
        alpha=[1, 1140],
        seed=729053,
        draws=draws,
        blocks=8,
        journals=n,
        generations=scope,
        estimable=len(names),
        effects=effects,
        decision=conclusion(effects, n),
    )
    # The sorted order of unsupported names is immaterial. Do not mutate the supplied report.
    clean = dict(report)
    result = dict(clean["decision"])
    base = dict(result["base"])
    base["components"] = {
        k: dict(group, unsupported=sorted(group["unsupported"]))
        for k, group in base["components"].items()
    }
    result["base"] = base
    clean["decision"] = result
    identical(expected, clean, "resampled intervals and decision")
    return diagnostics
