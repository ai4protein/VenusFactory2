"""Freeze calibration offers before scoring journal-disjoint 2021 batches."""
from collections import defaultdict
from fractions import Fraction as Q
from itertools import combinations
from math import fsum

import competence
from reader import digest, require, wire

ALTERNATIVES = ("ridge_2020", "ridge_pooled", "isotonic_2020", "mean")
SCALE = 10**12
BASIS = 10_000


def _fit(rows, name, gradients):
    state = competence.fit(rows)
    require(0 <= state.gradient_inf <= competence.GRADIENT_TOL, "ridge gradient")
    gradients[name] = state.gradient_inf
    return state


def _observables(row):
    return dict(nonempty=row["nonempty"], features=row["features"])


def _label(row):
    y = row["correct"]
    require(type(y) is bool and (not y or row["nonempty"] and row["available"]),
            "invalid recommendation label")
    return y


def _select(state, validation):
    # Match library.py's whole-population Brier loss, *without* offer rounding.
    estimates = [competence.predict(state, _observables(row)) for row in validation]
    outcomes = [_label(row) for row in validation]
    losses = {m: fsum((p[m]-y)**2 for p, y in zip(estimates, outcomes, strict=True))/len(outcomes)
              for m in competence.METHODS}
    return min(competence.METHODS, key=losses.get)


def _probabilities(obs, selected, original, recent, pooled):
    reference = competence.predict(original, obs)[selected]
    year = competence.predict(recent, obs)
    first_three = (year["ridge"], competence.predict(pooled, obs)["ridge"], year["isotonic"])
    values = (reference, *first_three, fsum(first_three)/3)
    require(all(0 <= p <= 1 for p in values) and (obs["nonempty"] or not any(values)),
            "invalid offer probabilities")
    return values


def _gains(probabilities, y):
    losses = [round((p-y)**2*SCALE) for p in probabilities]
    return tuple(losses[0]-loss for loss in losses[1:])


def _allocate(journals, count):
    bins = [[] for _ in range(count)]
    for key in sorted(journals, key=lambda j: (-len(journals[j]), j)):
        # min returns the first tied bin, in original index order.
        min(bins, key=len).extend(journals[key])
    order = sorted(range(count), key=lambda i: digest(f"version-episode-v1/{i}"))
    return [bins[i] for i in order]


def _batch(rows, gains):
    return tuple(Q(sum(gains[r["q"]][i] for r in rows)*BASIS, SCALE*len(rows))
                 for i in range(4))


def _episodes(batches):
    # A row starts as one batch across four alternatives. Transpose each
    # consecutive x,y,b,c group to give one (x,y,b,c) tuple per offer.
    waves = [tuple(zip(*batches[i:i+4], strict=True)) for i in range(0, len(batches), 4)]
    return tuple(tuple(waves[i:i+5]) for i in range(0, len(waves), 5))


def _duplicates(columns):
    return [[a, b] for a, b in combinations(columns, 2) if columns[a] == columns[b]]


def build(rows, selected):
    """Return exact exposure.wave inputs and an aggregate-only audit record."""
    years = {2019: [], 2020: [], 2021: []}
    seen = set()
    for r in rows:
        require(r["year"] in years and r["q"] not in seen, "year or repeated query")
        require(all(type(r[k]) is str and r[k] for k in ("journal", "q")), "anonymous key")
        require(type(r["nonempty"]) is bool and r["nonempty"] == (r["features"] is not None),
                "proposal status")
        seen.add(r["q"])
        years[r["year"]].append(r)
    train, validation, test = years.values()
    require(train and validation, "missing fitting or selection year")
    gradients = {}
    original = _fit(train, "2019", gradients)
    require(selected == _select(original, validation), "reference selection mismatch")

    journals = defaultdict(list)
    for row in test:
        journals[row["journal"]].append(row)
    earlier = {r["journal"] for r in train+validation}
    overlap = earlier.intersection(journals)
    n = min(8, len(journals)//20, len(test)//400)
    info = dict(selected=selected, alternatives=list(ALTERNATIVES), episodes=n,
                sufficient=bool(n), queries=len(test), journals=len(journals),
                earlier_journals=len(overlap), earlier_queries=sum(len(journals[j]) for j in overlap),
                gradient_inf=gradients, batch_sizes=[], batch_journals=[], allocation=None)
    if not n:
        return (), info

    bins = _allocate(journals, 20*n)
    info.update(batch_sizes=[len(b) for b in bins],
                batch_journals=[len({r["journal"] for r in b}) for b in bins],
                allocation=digest(wire([sorted((r["journal"], r["q"]) for r in b) for b in bins])))
    require(min(info["batch_sizes"]) > 0 and sum(info["batch_sizes"]) == len(test)
            and sum(info["batch_journals"]) == len(journals), "journal allocation")

    recent = _fit(validation, "2020", gradients)
    pooled = _fit(train+validation, "2019+2020", gradients)
    probs = {r["q"]: _probabilities(_observables(r), selected, original, recent, pooled)
             for r in test}
    # First access to 2021 labels follows the freeze of all five probabilities.
    gains = {r["q"]: _gains(probs[r["q"]], _label(r)) for r in test}
    batches = [_batch(b, gains) for b in bins]
    episodes = _episodes(batches)
    labels = ("reference", *ALTERNATIVES)
    info.update(
        predictions=digest(wire(probs)),
        duplicate_probabilities=_duplicates(dict(zip(labels, zip(*probs.values()), strict=True))),
        duplicate_gains=_duplicates(dict(zip(ALTERNATIVES, zip(*batches), strict=True))),
        zero_query_gains=[col.count(0) for col in zip(*gains.values())],
        zero_batch_gains=[col.count(0) for col in zip(*batches)],
        zero_offers=[sum(not any(wave[i]) for episode in episodes for wave in episode)
                     for i in range(4)],
    )
    return episodes, info
