"""Reconstruct anonymous title probabilities and terminal flags for assigned journals."""
from math import sqrt
import json
from statistics import NormalDist
import sys

from split import load_roster
from acquire import CACHE
from frame import ARCHIVE, HERE, digest, hashed, need, pack, save
from project_panel import _logistic, predict
from check_forecast import _fit

SEAL = CACHE / "transfer-test.json"
FLOW = HERE / "assignment.json"
PILOT = HERE / "pilot.json"


def menu_order(journal):
    return sorted(range(9), key=lambda m: hashed(f"transfer-menu/{journal}/{m}"))


def forecast(fit, values, ids):
    """Every paper must have two matching forecasts from independent solvers."""
    need(fit and ids and set(ids).isdisjoint(fit))
    need(len(set(fit + ids)) == len(fit) + len(ids))
    for i in fit + ids:
        w, flags = values[i]
        need(w and w == sorted(set(w)) and all(type(k) is int and 0 <= k < 2**32 for k in w))
        need(len(flags) == 2 and all(type(t) is int and t in (0, 1) for t in flags))
    samples = [values[k] for k in fit]
    forecasts = {i: [] for i in ids}
    for z in range(2):
        # A constant flag is an observed limitation. Do not drop that endpoint.
        model = _logistic([([words], flags[z]) for words, flags in samples])
        verify = _fit(samples, z)
        for i in ids:
            words, flags = values[i]
            p = predict(model, words)
            need(verify(words) == p and 0 <= p <= 1000000)
            forecasts[i].append((p, flags[z]))
    return forecasts


def sensitivity(n):
    q = json.loads(PILOT.read_bytes())["sensitivity"]
    factor = (NormalDist().inv_cdf(1 - 0.05/20) + NormalDist().inv_cdf(0.80))/sqrt(n)
    return {k: v["sd"] * factor for k, v in q.items()}


def test_batch(data, groups, seen, journals, training):
    # Deliberately filter by assignment before reading any projected inputs.
    fit = sorted((k for j in training for k in groups[j]), key=lambda k: hashed("transfer-fit/" + k))
    test = [k for j in journals for k in groups[j][:20]]
    need(set(journals).isdisjoint(training) and len(test) == 20*len(journals))
    keys = set(fit + test)
    values = {}
    dates = {}
    for row, projection in data:
        k = row["i"]
        if k in keys:
            need(k not in values and row["ok"])
            values[k] = projection
            dates[k] = row["p"]
    need(set(values) == keys)
    predictions = forecast(fit, values, test)
    rows, order, strict, exposed = [], [], [], []
    for j in journals:
        ids = groups[j][:20]
        strict.append(all(dates[ids[k]] < dates[ids[k+1]] for k in (3, 7, 11, 15)))
        order.append(menu_order(j))
        exposed.append(j in seen)
        rows.append([[[predictions[i][k][0] for i in ids],
                      [predictions[i][k][1] for i in ids]] for k in (0, 1)])
    need(all(sorted(row) == list(range(9)) for row in order))
    batch = dict(rows=rows, order=order, strict=strict, seen=exposed)
    info = dict(train_articles=len(fit), train_journals=len(training), test=len(journals),
                tied=len(rows)-sum(strict), seen=sum(exposed), signature=digest(pack(batch)),
                detectable=sensitivity(len(journals)))
    return batch, info
