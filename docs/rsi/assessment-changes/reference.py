"""Fitted reference forecasts and decisions for one new manuscript."""
from dataclasses import dataclass
from fractions import Fraction

import editions as e
from editions import need
from allocation import opaque
from intake import Point
import access_forecast as fit
from agent.scientist.evidence_lab import audit_policy as p
from agent.scientist.evidence_lab import forecast_review as q


@dataclass(frozen=True, slots=True)
class Model:
    basic: tuple
    rich: tuple
    rates: tuple
    pooled: int

    def __post_init__(self):
        need(all(type(t) is tuple for t in (self.basic, self.rich, self.rates)))
        need((len(self.basic), len(self.rich), len(self.rates)) == (3, 9, 6))
        need(all(type(v) is int for v in self.basic+self.rich))
        need(all(e.integer(v, 10, 990) for v in (*self.rates, self.pooled)))

    def transform(self, point):
        need(type(point) is Point)
        return q.Case(fit._predict(self.basic, point), fit._predict(self.rich, point),
                      self.rates[point.position], self.pooled, point.values)


def estimate(items):
    x, y = zip(*items, strict=True)
    need(len(y) == 82 and all(type(v) is Point for v in x) and all(e.integer(t, 0, 1) for t in y))
    mean = Fraction(sum(y)+1, len(y)+2)
    by_level = [[b for a,b in items if a.position == i] for i in range(6)]
    rates = tuple(fit._quantize((sum(k)+4*mean)/(len(k)+4)) for k in by_level)
    return Model(fit.logistic(x,y,2), fit.logistic(x,y,8), rates, fit._quantize(mean))


def library_keys(i, dates, bank, points, *, forward):
    """Only the target's first date can limit availability on later manuscripts."""
    need(type(forward) is bool and i not in bank and len(set(bank)) == len(bank))
    candidates = [k for k in bank if not forward or dates[k][1] < dates[i][0]]
    def order(j):
        return (abs(points[i].position - points[j].position),
                e.key("neighbour", opaque(i), opaque(j)), opaque(j))
    chosen = {}
    for j in sorted(candidates, key=order):
        chosen.setdefault(dates[j][1], j)
        if len(chosen) == 4:
            break
    need(len(chosen) == 4, "too few completed days")
    return tuple(chosen[t] for t in sorted(chosen))


def tracks(cases, known):
    need(type(cases) is tuple and len(cases) == 5 and all(type(t) is q.Case for t in cases))
    need(type(known) is tuple and len(known) == 4 and all(e.integer(y, 0, 1) for y in known))
    fixed = tuple(tuple(getattr(t, name) for t in cases) for name in ("base", "rich", "grouped"))
    updated = tuple(
        tuple(fit._quantize(Fraction(1000*sum(known[:j])+k*x.grouped, 1000*(j+k)))
              for j, x in enumerate(cases))
        for k in (2, 16)
    )
    return fixed + updated


def compare(values, known, offset):
    need(len(known) == 4 and len(values) == 5 and all(len(seq) == 5 for seq in values))
    need(e.integer(offset, 0, 3))
    sequence = (0, *(1+(offset+j)%4 for j in range(4)))
    stack = (0,)
    result = []
    for turn in range(1,5):
        keys = tuple(sequence[j] if j is not None else None for j in q.positions(stack, turn))
        options = tuple(None if k is None else q.Track(values[k][:turn], (values[k][turn],))
                        for k in keys)
        menu = q.Menu(options, known[:turn])
        choice = menu.empirical()
        result.append((keys, menu, choice))
        stack = p.transition(stack, turn, choice)
    return tuple(result)


@dataclass(frozen=True, slots=True)
class Episode:
    support: tuple
    known: tuple
    cases: tuple
    values: tuple
    path: tuple

    def alternatives(self):
        last = self.cases[-1]
        return dict(basic=last.base, rich=last.rich, position=last.grouped, pooled=last.pooled,
                    persistence=10, average=e.averaged(last.base+last.rich+last.grouped, 3),
                    fast=self.values[3][-1], slow=self.values[4][-1])

    def comparison(self):
        _, menu, choice = self.path[-1]
        forecasts = tuple(v.new[0] if v else None for v in menu.tracks)
        return forecasts, choice


def make(i, index, dates, bank, points, observed, model, *, forward):
    """No argument for the evaluation outcome, also for historical exercises."""
    need(i not in observed and set(observed) == set(bank))
    need(all(e.integer(y, 0, 1) for y in observed.values()))
    supporting = library_keys(i, dates, bank, points, forward=forward)
    known = tuple(observed[v] for v in supporting)
    cases = tuple(model.transform(points[j]) for j in (*supporting, i))
    values = tracks(cases, known)
    return Episode(supporting, known, cases, values, compare(values, known, index%4))


def opportunities(episode, changed):
    """Possible and realized terminal events. An omission is relative to keeping."""
    need(e.integer(changed, 0, 1))
    options, action = episode.comparison()
    losses = tuple(None if v is None else (v-1000*changed)**2 for v in options)
    result = {}
    for j, verb in enumerate(("install", "return"), start=1):
        allowed = losses[j] is not None
        gain = losses[0]-losses[j] if allowed else 0
        result.update({
            verb+"_offered": int(allowed), verb+"_benefit": int(gain >= 1000),
            verb+"_harm": int(gain <= -1000),
            verb+"_chosen": int(action == j),
            verb+"_mistake": int(action == j and gain <= -1000),
            verb+"_refused": int(action == 0 and gain >= 1000),
        })
    result["keep_mistake"] = int(action == 0 and losses[0]-min(v for v in losses if v is not None) >= 1000)
    return result
