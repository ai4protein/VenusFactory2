"""Paired learning contrasts under journal and member sampling."""
from collections import Counter
from fractions import Fraction as Q

import numpy as np

from deposit_service import need, sha
from access_actions import report
import access_statistics as scores

UNIT = 10*scores.SCALE
SEEDS = {"journal": 300041, "member": 300042}
IDENTITY = ("family", "metric", "reference", "criterion")
HEADER = (*IDENTITY, "estimate", "positive_blocks", "block_min", "block_max", "member_min", "member_max",
          "fit_free_n", "fit_free", "neither_n", "neither",
          "journal_lo", "journal_hi", "journal_pass", "member_lo", "member_hi", "member_pass")


def decimal(value):
    return format(float(value), ".12f") if value is not None else ""


def paired(values, labels, seed, repetitions):
    """Compress all journals of each member, with a final row to track the variable denominator."""
    levels = list(dict.fromkeys(labels))
    m = len(levels)
    r, b, n = values.shape
    need(b == 12 and len(labels) == n and levels == list(range(m)) and m > 0)
    if n == m:
        compressed = values
    else:
        compressed = np.zeros((r, b, m), dtype=np.int64)
        for j, level in enumerate(labels):
            compressed[:, :, level] += values[:, :, j]
    population = Counter(labels)
    sizes = np.array([population[k] for k in levels], dtype=np.int64)
    count = np.broadcast_to(sizes[None, None, :], (1, b, m))
    pooled = np.concatenate([compressed, count], axis=0)
    draws = scores.resample(pooled, seed, repetitions)
    denominator = draws[:, -1]
    need(np.all(denominator >= 12*m) and np.all(denominator <= 12*m*int(max(sizes))))
    need(int(np.abs(draws).max())*int(max(denominator)) < 2**63)
    return draws[:, :-1], denominator


def digest(v):
    return sha(v.astype("<i8").tobytes())


def limits(sums, multiplicities):
    # Check every adjacent comparison by integer cross-multiplication. A bad float sort stops here.
    idx = np.argsort(sums/multiplicities, kind="stable")
    s, d = sums[idx], multiplicities[idx]
    need(np.all(s[1:]*d[:-1] >= s[:-1]*d[1:]))
    observed, endpoints = [], []
    for q in (1, 39):
        p, weight = divmod((len(s)-1)*q, 40)
        pair = [Q(int(s[k]), int(d[k])) for k in (p, min(p+1, len(s)-1))]
        observed.extend([[x.numerator, x.denominator] for x in pair])
        endpoints.append(((40-weight)*pair[0]+weight*pair[1])/(40*UNIT))
    return endpoints, observed


def interval(matrix, ids, seed, trials):
    draws, counts = paired(matrix, ids, seed, trials)
    facts = dict(seed=seed, repetitions=trials, sizes=digest(counts), contrasts={})
    result = []
    for i in range(len(matrix)):
        vector = draws[:, i]
        bounds, ranked = limits(vector, counts)
        result.append((bounds, dict(draws=digest(vector), ranks=ranked)))
    return result, facts


def omissions(vals, sizes, weights):
    totals = sum(vals)
    ratios = [Q(totals-v, UNIT*(weights-s)) for v, s in zip(vals, sizes, strict=True) if s < weights]
    return (min(ratios), max(ratios)) if ratios else (None, None)


def calculate(raw, members, contact, trials=scores.REPEATS):
    groups = len(members)
    cube, tags = scores.load(raw, groups)
    need(len(contact) == groups and not tags[:, 0].any())
    need(all(type(v) is bool for v in contact))
    keys, matrices = scores.differences(cube)
    population = Counter(members)
    sizes = list(population.values())
    unit_count = 12*groups
    chances = {key: {family: [] for family in scores.FAMILIES} for key in SEEDS}
    facts = dict(journals=groups, sizes=sizes, scale=UNIT, blocks=12, contrasts={}, analysis={})
    draws = {}
    for label, seed in SEEDS.items():
        ids = members if label == "member" else list(range(groups))
        draws[label], facts["analysis"][label] = interval(matrices, ids, seed, trials)
    masks = [~tags[:, 1], ~tags[:, 1] & ~np.array(contact, dtype=bool)]
    output = []
    for i, (key, mat) in enumerate(zip(keys, matrices, strict=True)):
        family, metric, versus, test = key
        name = metric+"_"+versus
        need(name not in facts["contrasts"])
        block = mat.sum(axis=1).tolist()
        sums = [int(mat[:, np.array(members) == v].sum()) for v in population]
        need(sum(block) == sum(sums))
        estimate = Q(sum(block), unit_count*UNIT)
        drop_block = omissions(block, [groups]*12, unit_count)
        drop_member = omissions(sums, [12*k for k in sizes], unit_count)
        subset = [[int(mask.sum()), int(mat[:, mask].sum())] for mask in masks]
        facts["contrasts"][name] = dict(by_block=block, by_member=sums, without_matches=subset)
        line = [*key, decimal(estimate), sum(b > 0 for b in block)]
        line.extend(map(decimal, drop_block+drop_member))
        for left, total in subset:
            line.extend((left, decimal(Q(total, UNIT*12*left)) if left else ""))
        for label in SEEDS:
            (lo, hi), data = draws[label][i]
            need(lo <= hi)
            if test == "gain":
                passed = estimate >= Q(1, 500) and lo > 0
            elif test == "positive":
                passed = lo > 0
            else:
                need(test == "noninferior")
                passed = lo > Q(-1, 500)
            facts["analysis"][label]["contrasts"][name] = data
            chances[label][family].append(passed)
            line.extend((decimal(lo), decimal(hi), int(passed)))
        output.append(line)
    for label, by_family in chances.items():
        need([len(v) for v in by_family.values()] == [19, 9, 9])
        facts["analysis"][label]["families"] = {
            f: dict(passed=all(v), met=sum(v), required=len(v)) for f, v in by_family.items()}
    average = report(("task", "arm", "generation", *scores.METRICS), scores.means("link", cube))
    return average, report(HEADER, output), facts


def evidence(result, primary):
    need(set(primary) == set(scores.FAMILIES) and all(type(v) is bool for v in primary.values()))
    eligible = len(result["sizes"]) >= 20
    joint = {family: eligible and primary[family] and
             all(result["analysis"][k]["families"][family]["passed"] for k in SEEDS)
             for family in primary}
    return dict(primary=primary, sufficient_members=eligible, external=joint)
