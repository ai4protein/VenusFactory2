"""Reconstruct the TRANSFER.md partition and all four exact Brier gains.

The submitted episodes contain only gains. This checks consistency with the
prescribed partition, not the identity of assignments with identical gains.
"""
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from heapq import heappop, heappush
from math import fsum

from competence import METHODS, fit, predict


def check(ok, message):
    if not ok:
        raise ValueError("Episode audit failed at " + message)


def _split(rows):
    years = {2019: [], 2020: [], 2021: []}
    seen = set()
    for row in rows:
        q, y = row["q"], row["year"]
        check(q not in seen, "duplicate query")
        seen.add(q)
        check(type(y) is int and y in years, "year")
        check(all(type(row[s]) is bool for s in ("available", "nonempty", "correct")),
              "proposal flags")
        check(row["nonempty"] == (row["features"] is not None), "proposal features")
        check(not row["correct"] or row["available"] and row["nonempty"], "impossible hit")
        years[y].append(row)
    return years[2019], years[2020], years[2021]


def _partition(queries, sizes, k):
    """Place whole journals by the load/index pair, then permute the bin indices."""
    queue = [(0, i) for i in range(k)]
    location = {}
    for journal in sorted(sizes, key=lambda key: (-sizes[key], key)):
        load, i = heappop(queue)
        location[journal] = i
        heappush(queue, (load+sizes[journal], i))
    bins = [[] for _ in range(k)]
    for row in queries:
        bins[location[row["journal"]]].append(row)
    check(all(load == len(bins[i]) > 0 for load, i in queue), "bin load")

    def order(i):
        return sha256(f"version-episode-v1/{i}".encode("ascii")).digest()

    ordered = [bins[i] for i in sorted(range(k), key=order)]
    seen, venues = set(), set()
    for batch in ordered:
        represented = {r["journal"] for r in batch}
        check(venues.isdisjoint(represented), "journal split")
        venues.update(represented)
        for row in batch:
            check(row["q"] not in seen, "overlapping batches")
            seen.add(row["q"])
    check(len(seen) == len(queries) and venues == set(sizes), "incomplete assignment")
    return ordered


def _view(row):
    return {"features": row["features"], "nonempty": row["nonempty"]}


def _models(first, second, selected):
    check(first and second, "missing development split")
    old = fit(first)
    losses = {key: [] for key in METHODS}
    for row in second:
        scores = predict(old, _view(row))
        for key in METHODS:
            losses[key].append((scores[key]-row["correct"])**2)
    winner = min(METHODS, key=lambda name: fsum(losses[name])/len(second))
    check(winner == selected, "2020 reference selection")
    return old, fit(second), fit(first+second)


def _gains(batch, selected, models):
    old, last, pooled = models
    totals = [0]*4
    for row in batch:
        if not row["nonempty"]:
            # Zero for every estimator. Still count this query in the denominator.
            continue
        view = _view(row)
        ref = predict(old, view)[selected]
        recent = predict(last, view)
        changes = (recent["ridge"], predict(pooled, view)["ridge"], recent["isotonic"])
        alternatives = (*changes, fsum(changes)/3)
        y = row["correct"]
        # Round the five losses separately, before subtraction or averaging.
        base = round((ref-y)**2 * 10**12)
        for j, probability in enumerate(alternatives):
            totals[j] += base - round((probability-y)**2 * 10**12)
    return tuple(Fraction(v, len(batch)*10**8) for v in totals)


def verify(rows, selected, episodes):
    """Validate the complete tuple of episodes and return coverage counts."""
    first, second, queries = _split(rows)
    sizes = Counter(x["journal"] for x in queries)
    earlier = {x["journal"] for x in first+second}
    n = min(8, len(sizes)//20, len(queries)//400)
    check(type(episodes) is tuple and len(episodes) == n, "number of episodes")
    coverage = dict(episodes=n, queries=len(queries), journals=len(sizes),
                    recurring_journals=len(earlier.intersection(sizes)),
                    recurring_queries=sum(sizes[j] for j in earlier), bin_sizes=[])
    if not n:
        return coverage
    models = _models(first, second, selected)
    ordered = _partition(queries, sizes, n*20)
    coverage["bin_sizes"] = [len(batch) for batch in ordered]
    for e, episode in enumerate(episodes):
        check(type(episode) is tuple and len(episode) == 5, f"episode {e}")
        for g, wave in enumerate(episode):
            where = f"episode {e}, wave {g+1}"
            check(type(wave) is tuple and len(wave) == 4, where)
            for j, offer in enumerate(wave):
                check(type(offer) is tuple and len(offer) == 4
                      and all(type(v) is Fraction for v in offer), f"{where}, offer {j}")
            for t, label in enumerate("xybc"):
                expected = _gains(ordered[20*e+4*g+t], selected, models)
                for j, value in enumerate(expected):
                    check(wave[j][t] == value, f"{where}, offer {j}, batch {label}")
    return coverage
