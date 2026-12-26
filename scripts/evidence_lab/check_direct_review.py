"""Independent replay of calibration, offer orientation and transfer losses.

All observations are supplied as numerical tables. No imports from the
production scorer, generator, control model or acquisition client.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from fractions import Fraction
from hashlib import sha256
from itertools import product
from math import fsum, isfinite, sqrt
from statistics import stdev


ARMS = ("learn", "reset", "fixed", "state")
PATHS = range(1, 7)
BASE = (0, 0, 0, 50, 0, 0, 0)
STEPS = (0, -1, 1, -2, 2)
BLOCK = 144
INITIAL = {"seed": list(BASE), "axis": [0]*7, "judge": [0, 50, 0]}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def ordered(year, row, prior):
    observations = []
    for q, sequence in enumerate(row["reviews"]):
        require(len(sequence) == 9, "Incomplete query")
        for i in range(3):
            prefix = f'vf-direct-pairs-v1|{year}|{row["topic"]}|{q}|{3*i}|'
            order = sorted(range(16), key=lambda j: sha256((prefix+str(j)).encode("ascii")).hexdigest())
            for a in range(0, 16, 2):
                incumbent, candidate = order[a:a+2]
                differences = [p[candidate]-p[incumbent] for p in sequence[3*i:3*i+3]]
                observations.append((prior[incumbent][candidate], *differences))
    require(len(observations) == BLOCK, "Incorrect group width")
    return tuple(observations)


def historical(data):
    sums = [0]*16
    calibration = []
    for year in (2024, 2025):
        def key(row):
            return sha256(f'vf-direct-split-v1|{year}|{row["topic"]}'.encode()).hexdigest()
        rows = sorted(data[year], key=key)
        require(len(rows) == 89, "Incomplete historical year")
        for row in rows[:17]:
            for sequence in row["reviews"]:
                for pool in sequence:
                    for i, value in enumerate(pool):
                        sums[i] += value
        calibration.extend((year, r) for r in rows[17:29])
    prior = [[round(Fraction(v-u, 1836)) for v in sums] for u in sums]
    return prior, tuple(case for yr, row in calibration for case in ordered(yr, row, prior))


def reward(key, obs):
    h, x, y, z = obs
    p, g, d, w, q, t, e = key
    if (x-g)*100+p*h <= (100*d if x*h < 0 else 0):
        return 0
    decide = w*(x-y)+q*h+100*(y-t)
    return y+z if decide > (100*e if y*h < 0 else 0) else y


def selected(program, train, common):
    base = BASE if common else program["seed"]

    def rule(index):
        vals = [u+index*v for u, v in zip(base, program["axis"], strict=True)]
        return tuple(min(1200, max(0, x)) if i in (0, 4)
                     else min(100, max(x, 0)) if i == 3
                     else min(3000, max(x, -3000)) for i, x in enumerate(vals))

    available = [rule(i) for i in STEPS]
    losses = [sum(max(y, 0)+max(z, 0)-reward(candidate, (h, x, y, z)) for h, x, y, z in train)
              for candidate in available]
    best = min(range(5), key=losses.__getitem__)
    return dict(rule=list(available[best]), scores=losses, step=STEPS[best], judge=program["judge"])


def grid(train):
    values = (4, 0, 1, 2, 8)

    def total(weights):
        a, b = weights
        return sum(y+z*(x+y > -b*h) for h, x, y, z in train if x > -a*h)
    p, q = max(product(values, repeat=2), key=total)
    rows = defaultdict(list)
    for _, x, y, z in train:
        rows[x].append((y, z))
    trial, final = {}, {}
    for x, obs in rows.items():
        distinct = set(y for y, _ in obs)
        gains = {t: sum(z for y, z in obs if y == t) for t in distinct}
        final.update({f"{x},{t}": v > 0 for t, v in gains.items()})
        trial[str(x)] = sum(y for y, _ in obs) > -sum(v for v in gains.values() if v > 0)
    return dict(px=p, pr=q, trial=trial, **{"continue": final})


def check_fits(histories, fits, train):
    require(grid(train) == fits["controls"], "Independent calibration disagreement")
    cache = {}

    def expected(p, common=False):
        key = tuple(BASE if common else p["seed"]), tuple(p["axis"])
        if key not in cache:
            cache[key] = selected(p, train, common)
        return dict(cache[key], judge=p["judge"])

    bank = {}
    for c in PATHS:
        donors = []
        for arm in ARMS:
            key = f"{c}-{arm}"
            events = histories[key]
            programs = [INITIAL]+[r["retained"] for r in events]
            for common in (False, True):
                m = f"{c}-common_{arm}" if common else key
                require(fits["checkpoints"][m] == [expected(p, common) for p in programs], "Different fit "+m)
            for g, row in enumerate(events[1:], 2):
                challenger = row["proposed"] or row["before"]
                donors.append(dict(parent=expected(row["before"]), challenger=expected(challenger),
                                   path=c, arm=arm, generation=g, action=row["action"]))
        require(len(donors) == 16 and fits["offers"][str(c)] == donors, "Changed donor")
        bank[c] = [(tuple(d["parent"]["rule"]), tuple(d["challenger"]["rule"])) for d in donors]
    return bank


def control_reward(name, controls, row):
    h, x, y, z = row
    if name == "none":
        return 0
    if name == "all":
        return y+z
    if name == "nonstrict":
        return y+z*(x+y >= 0) if x >= 0 else 0
    if name == "prior_only":
        return (y+z)*(h > 0)
    if name == "empirical":
        if not controls["trial"].get(str(x), x >= 0):
            return 0
        return y+z*controls["continue"].get(f"{x},{y}", x+y >= 0)
    a, b = {"strict": (0, 0), "prior4": (4, 4),
            "calibrated": (controls["px"], controls["pr"])}[name]
    return y+z*(x+y+b*h > 0) if x+a*h > 0 else 0


def compare(values, observed):
    require(len(observed) == len(values) and all(
        type(w) in (float, int) and isfinite(w) and abs(v-w) <= 1e-12
        for v, w in zip(values, observed, strict=True)), "Loss vector discrepancy")


def verify(year, rows, prior, bank, fits, result):
    """Reconstruct both layers from earned credit, preserving the 80-slot bank."""
    groups = [ordered(year, row, prior) for row in rows]
    baselines = [sum(max(0, y)+max(0, z) for _, _, y, z in group) for group in groups]
    cache = {}

    def earn(key):
        if key not in cache:
            cache[key] = [sum(reward(key, item) for item in group) for group in groups]
        return cache[key]

    def primary(c, m, g):
        t = m if m != "continue" else "learn"
        name = f"{c}-{t}"
        if name not in fits["checkpoints"]:
            if m not in cache:
                cache[m] = [sum(control_reward(m, fits["controls"], item) for item in group) for group in groups]
            values = cache[m]
        else:
            rule = list(fits["checkpoints"][name][g]["rule"])
            if m == "continue":
                # The sentinel below exceeds the full signed range of both observations.
                rule[3:] = [0, 0, -10001, 0]
            values = earn(tuple(rule))
        return [(r-o)/28800 for r, o in zip(baselines, values, strict=True)]

    methods = {"all", "none", "empirical", "nonstrict", "strict", "calibrated", "prior4", "prior_only",
               "continue", *ARMS, *("common_"+k for k in ARMS)}
    require(set(result["losses"]) == methods, "Incomplete ranking methods")
    require(set(result["supervisor"]) == {"all", "none", *ARMS}, "Incomplete supervisor methods")
    count = 0
    for c in PATHS:
        for m, table in result["losses"].items():
            for g in range(6):
                compare(primary(c, m, g), table[str(c)][g])
                count += len(groups)

    # A changed rule earns the difference between alternative returns.
    gains = {}
    for c, pairs in bank.items():
        gains[c] = [[round(Fraction(new-old, 288)) for old, new in zip(earn(a), earn(b), strict=True)]
                    for a, b in pairs]
    triples = len(groups)//3
    support = Counter()
    for index in range(triples):
        observations = [change[3*index:3*index+3] for entries in gains.values() for change in entries]
        support["supervisor_positive"] += any(a > 0 and d > 0 for a, _, d in observations)
        support["supervisor_negative"] += any(a > 0 and d < 0 for a, _, d in observations)
    for group in groups:
        support["positive"] += any(x > 0 and z > 0 for _, x, _, z in group)
        support["negative"] += any(x > 0 and z < 0 for _, x, _, z in group)
    require(all(result["support"][k] == n for k, n in support.items()), "Sign support discrepancy")
    for c in PATHS:
        offers = [change for peer in PATHS if peer != c for change in gains[peer]]
        require(len(offers) == 80, "Missing suppliers")
        for m, table in result["supervisor"].items():
            for g in range(6):
                if m in ARMS:
                    admission, weight, cutoff = fits["checkpoints"][f"{c}-{m}"][g]["judge"]
                else:
                    admission = cutoff = -10001 if m == "all" else 10001
                    weight = 0
                totals = [0]*triples
                for change in offers:
                    for j in range(triples):
                        a, b, d = change[3*j:3*j+3]
                        played = a > admission
                        kept = played and weight*(a-b) > 100*(cutoff-b)
                        totals[j] += max(0, b)+max(0, d)-played*b-kept*d
                compare([t/16000 for t in totals], table[str(c)][g])
                count += triples
    return dict(verified=count, groups=len(groups), triples=triples, **support)


def contrast(table, left, g, right):
    matrix = [[a-b for a, b in zip(table[left][str(c)][g], table[right][str(c)][5], strict=True)]
              for c in PATHS]

    def mean(values):
        return fsum(values)/len(values)

    by_path = [mean(v) for v in matrix]
    by_group = [mean(v) for v in zip(*matrix, strict=True)]
    pooled = mean(by_group)
    se = sqrt(stdev(by_path)**2/6+stdev(by_group)**2/len(by_group))
    return pooled, se


def verify_statistics(result, statistics):
    n = 0
    for section, key, references in (
            ("ranking", "losses", ("g1", "late", "reset", "fixed", "state", "prior4", "calibrated",
                                   "nonstrict", "common_g1", "common_reset")),
            ("supervisor", "supervisor", ("g0", "g1", "reset", "state", "all"))):
        records = statistics[section]["contrasts"]
        require(set(records) == set(references), "Wrong contrast family")
        for ref in references:
            target = "common_learn" if ref.startswith("common_") else "learn"
            g = {"g0": 0, "g1": 1, "common_g1": 1, "late": 3}.get(ref, 5)
            point, se = contrast(result[key], target if g < 5 else ref, g, target)
            width = 6.13836972712*se
            r = records[ref]
            compare([point, se, point-width, point+width], [r["pp"], r["se"], *r["adjusted"]])
            n += 1
    return n
