"""Fit fixed reference forecasts and check opportunity counts on development records only."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, asdict
from decimal import Decimal as D, ROUND_HALF_UP, localcontext
from fractions import Fraction
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import calendar_roles as dates
import receipts
import source as s
from source import require
from study_runtime import (audit_policy as p, forecast_review as q, access_forecast as fit,
                           verify_forecasts as verify, independent, reference, editions as e)


@dataclass(frozen=True, slots=True)
class Point:
    position: int
    values: tuple


def features(row):
    e0 = 1000*row.topic
    f, g = p.scaled(row.abstract-175, 175), p.scaled(row.title-15, 15)
    extra = (f*f, g*g, e0*f, e0*g, f*g)
    fields = (e0, f, g, *(p.scaled(n, 10**6) for n in extra))

    def quantize(v):
        return max(-1000, min(1000, int((v*1000).quantize(D(1), rounding=ROUND_HALF_UP))))

    a = D(row.topic)
    b = D(quantize(D(row.abstract)/175-1))/1000
    c = D(quantize(D(row.title)/15-1))/1000
    check = (a, b, c, b*b, c*c, a*b, a*c, b*c)
    require(fields == tuple(map(quantize, check)))
    index = (0 if row.abstract < 125 else 1 if row.abstract < 200 else 2) + 3*row.topic
    require(index == row.stratum)
    return Point(index, fields)


@dataclass(frozen=True, slots=True)
class Model:
    basic: tuple
    rich: tuple
    rates: tuple
    pooled: int

    def case(self, x):
        return q.Case(fit._predict(self.basic, x), fit._predict(self.rich, x),
                      self.rates[x.position], self.pooled, x.values)


def fit_model(fitting):
    xs, ys = zip(*fitting, strict=True)
    require(all(type(y) is int and y in (0, 1) for y in ys) and 0 < sum(ys) < len(ys))
    pooled = Fraction(1+sum(ys), 2+len(xs))
    groups = [[flag for item, flag in fitting if item.position == j] for j in range(6)]
    rates = tuple(fit._quantize((sum(ys)+4*pooled)/(len(ys)+4)) for ys in groups)
    model = Model(fit.logistic(xs, ys, 2), fit.logistic(xs, ys, 8), rates, fit._quantize(pooled))
    with localcontext() as ctx:
        ctx.prec = 48
        verify._fit(fitting, 2, model.basic)
        verify._fit(fitting, 8, model.rich)
        n = Counter((x.position, y) for x, y in fitting)
        rate = (1+sum(ys))/D(2+len(ys))
        require(model.pooled == verify._prob(rate))
        for index in range(6):
            require(model.rates[index] ==
                    verify._prob((n[index, 1]+4*rate)/(n[index, 1]+n[index, 0]+4)))
    return model


def episode(index, target, support, points, known, model):
    require(len(support) == len(set(support)) == 4 and target not in support and target not in known)
    outcomes = tuple(known[t] for t in support)
    inputs = tuple(points[t] for t in (*support, target))
    cases = tuple(model.case(point) for point in inputs)
    scores = reference.tracks(cases, outcomes)
    path = reference.compare(scores, outcomes, index % 4)
    item = reference.Episode(tuple(support), outcomes, cases, scores, path)
    with localcontext() as ctx:
        ctx.prec = 48
        table = independent.series(inputs, outcomes, model, item)
    verify.verify_path(outcomes, table, index % 4, path)
    return item


def teaching(records):
    points = {k: features(row) for k, row in dates.parse(records["features"]).items()}
    flags = {k: dates.flag(table) for k, table in records["dates"].items()}
    fit_ids, bank, waves = records["fit"], records["bank"], records["waves"]
    order = [*fit_ids, *bank, *(t for wave in waves for t, _ in wave)]
    require(len(order) == len(set(order)) and set(order) == set(points) == set(flags))
    require(len(waves) == 4 and len(fit_ids) >= 60 and len(bank) >= 30)
    require(all(40 <= len(w) <= 64 for w in waves))
    fitting = [(points[k], flags[k]) for k in fit_ids]
    known = {k: flags[k] for k in bank}
    counts = []
    failures = []
    roles = [fit_ids, bank, *[[k for k, _ in w] for w in waves]]
    for slot, ids in enumerate(roles):
        yes = sum(flags[k] for k in ids)
        counts.append([yes, len(ids)-yes])
        if min(counts[-1]) < (16 if slot == 0 else 0 if slot == 1 else 6):
            failures.append(("fit" if slot == 0 else f"wave {slot-1}")+" event count")
    report = dict(events=counts, failures=failures, admitted=False)
    if failures:
        return report, None
    model = fit_model(fitting)
    report["model"] = asdict(model)
    materials, opportunities = [], []
    for wave in waves:
        examples = []
        errors = Counter()
        outcomes = []
        for i, (target, support) in enumerate(wave):
            task = episode(i, target, support, points, known, model)
            result = reference.opportunities(task, flags[target])
            require(independent.consequences(*task.comparison(), flags[target]) == result)
            errors.update(result)
            examples.append(task)
            outcomes.append(flags[target])
        materials.append((tuple(examples), tuple(outcomes)))
        opportunities.append(dict(errors))
    report["counts"] = opportunities
    for action in ("install", "return"):
        for effect in ("benefit", "harm"):
            key = action+"_"+effect
            numbers = [o[key] for o in opportunities]
            if sum(numbers) < 12 or sum(v > 0 for v in numbers) < 3:
                failures.append(key)
    for key in ("install_mistake", "return_mistake", "keep_mistake"):
        if not any(o[key] for o in opportunities):
            failures.append(key)
    report["admitted"] = not failures
    return report, (fitting, materials, model) if not failures else None


def develop(folder, partition):
    s.check_directory(folder)
    info = s.read(folder/"partitions.json", partition)
    eligibility = s.read(folder/"eligibility.json", info["eligibility"])
    require(eligibility["allocation"]["sufficient"] and not eligibility["allocation"]["failures"])
    data = s.read(folder/"teaching.local", info["contents"]["teaching.local"])
    result, study = teaching(data)
    result.update(partition=partition, method=s.sha((s.AREA/"ADMISSION.md").read_bytes()))
    return result, study


def entry(folder, partition, save):
    result, _ = develop(folder, partition)
    record = folder/"admission.json"
    if save:
        receipts.put(record, result)
    require(s.encoded(result) == s.encoded(s.read(record)))
    print("Teaching eligibility", result["admitted"], result["failures"], s.sha(s.encoded(result)))


if __name__ == "__main__":
    require(len(sys.argv) == 4 and sys.argv[1] in ("--record", "--check"))
    sys.addaudithook(e.offline)
    entry(Path(sys.argv[2]), sys.argv[3], sys.argv[1] == "--record")
