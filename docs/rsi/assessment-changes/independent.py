"""Numerical crosschecks without the library selection function, formula evaluator or stack."""
from collections import defaultdict
from decimal import Decimal as D, localcontext
from fractions import Fraction
from hashlib import sha256
import json

from editions import need
import verify_forecasts as verify


def _code(*items):
    return sha256(json.dumps(["edition33", *items], separators=(",", ":")).encode()).hexdigest()


def independent_selection(i, dates, bank, points, forward):
    def priority(j):
        diff = abs(points[j].values[0] - points[i].values[0])
        target, candidate = _code("ordinal",i), _code("ordinal",j)
        return diff, _code("neighbour",target,candidate), candidate

    group = defaultdict(list)
    for j in bank:
        when = dates[j][1]
        if forward and when >= dates[i][0]:
            continue
        group[when].append(j)
    need(len(group) >= 4)
    best = [min(mem, key=priority) for mem in group.values()]
    chosen = sorted(best, key=priority)[:4]
    return tuple(sorted(chosen, key=lambda idx: dates[idx][1]))


def regression(rows, model):
    with localcontext() as ctx:
        ctx.prec = 48
        verify._fit(rows, 2, model.basic)
        verify._fit(rows, 8, model.rich)
        counts = defaultdict(int)
        for x, y in rows:
            counts[x.values[0], y] += 1
        avg = (D(1) + sum(y for _,y in rows))/(len(rows)+2)
        need(model.pooled == verify._prob(avg))
        for level, v in enumerate(range(-1000,1001,400)):
            positive, negative = counts[v,1], counts[v,0]
            need(model.rates[level] == verify._prob((positive+4*avg)/(positive+negative+4)))


def series(features, outcomes, model, seen):
    table = []
    for t, (x, case) in enumerate(zip(features, seen.cases, strict=True)):
        need(case.features == x.values)
        result = []
        for coefs in (model.basic, model.rich):
            v = D(coefs[0])/10**9
            for coeff, z in zip(coefs[1:], x.values[:len(coefs)-1], strict=True):
                v += D(coeff*z)/10**12
            result.append(verify._prob(1/(1+(-v).exp())))
        rate = model.rates[x.position]
        result.append(rate)
        need((case.base, case.rich, case.grouped, case.pooled) == (*result, model.pooled))
        for k in (2, 16):
            level = Fraction(rate, 1000)
            result.append(verify._prob(level+sum((y-level for y in outcomes[:t]), Fraction())/(t+k)))
        table.append(result)
    cols = tuple(zip(*table, strict=True))
    need(cols == seen.values)
    end = table[-1]
    need(seen.alternatives() == dict(
        basic=end[0], rich=end[1], position=end[2], pooled=model.pooled, persistence=10,
        average=verify._prob(D(sum(end[:3]))/3000), fast=end[3], slow=end[4],
    ))
    return cols


def exercise(i, step, dates, bank, points, observed, model, seen, *, forward):
    chosen = independent_selection(i, dates, bank, points, forward)
    known = tuple(observed[j] for j in chosen)
    need(seen.support == chosen and seen.known == known and i not in observed)
    with localcontext() as ctx:
        ctx.prec = 48
        values = series([points[v] for v in (*chosen, i)], known, model, seen)
    verify.verify_path(known, values, step%4, seen.path)
    keys, _, action = seen.path[-1]
    expected = tuple(values[k][4] if k is not None else None for k in keys)
    need(seen.comparison() == (expected, action))
    return expected, action


def consequences(preds, action, label):
    """Check threshold decisions in unscaled Brier units."""
    score = {i:(D(v)/1000-label)**2 for i,v in enumerate(preds) if v is not None}
    benefit = {i for i,loss in score.items() if loss+D("0.001") <= score[0]}
    adverse = {i for i,loss in score.items() if score[0]+D("0.001") <= loss}
    events = {"keep_mistake": int(action == 0 and bool(benefit))}
    for j,name in ((1,"install_"),(2,"return_")):
        events[name+"offered"] = int(j in score)
        events[name+"benefit"] = int(j in benefit)
        events[name+"harm"] = int(j in adverse)
        events[name+"chosen"] = int(j == action)
        events[name+"mistake"] = int(j == action and j in adverse)
        events[name+"refused"] = int(action == 0 and j in benefit)
    return events
