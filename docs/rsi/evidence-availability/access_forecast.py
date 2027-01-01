"""Reference forecasts and common comparison paths for the coverage experiment."""
from dataclasses import dataclass
from fractions import Fraction
from math import exp, fsum, log

from agent.scientist.evidence_lab import audit_policy as p
from agent.scientist.evidence_lab import forecast_review as q

from availability import need
from access_records import words, field

UNIT = 1_000_000_000


@dataclass(frozen=True, slots=True)
class Features:
    values: tuple
    band: int

    def __post_init__(self):
        need(type(self.values) is tuple and len(self.values) == 8)
        need(all(type(v) is int and -1000 <= v <= 1000 for v in self.values))
        need(type(self.band) is int and 0 <= self.band <= 3)


def features(row, clean):
    name = clean(field(row, "title"))
    byline = field(row, "authorString")
    parts = words(name)
    count = len(parts)
    authors = sum(bool(words(v)) for v in byline.split(","))
    need(count and authors)
    chars = sum(map(len, parts))
    digits = sum(any(c.isdigit() for c in w) for w in parts)
    year = int(row["firstPublicationDate"][:4])
    need(2023 <= year <= 2025)
    x = (p.scaled(count-14, 14), p.scaled(authors-8, 8), p.scaled(chars-6*count, 4*count),
         p.scaled(4*digits, count), 1000*int(":" in name or "?" in name),
         1000*int(not name.isascii()), (year-2024)*1000, 1000*int(not byline.isascii()))
    return Features(x, sum(authors > boundary for boundary in (1, 4, 8)))


def _dot(x, y):
    return fsum(a*b for a, b in zip(x, y, strict=True))


def _sigmoid(t):
    e = exp(-abs(t))
    return 1/(1+e) if t >= 0 else e/(1+e)


def _solve(matrix, rhs):
    """Gaussian elimination with pivoting on a small penalized information matrix."""
    size = len(rhs)
    rows = [[*row, val] for row, val in zip(matrix, rhs, strict=True)]
    for i in range(size):
        j = max(range(i, size), key=lambda k: abs(rows[k][i]))
        rows[i], rows[j] = rows[j], rows[i]
        scale = rows[i][i]
        need(abs(scale) > 1e-12)
        rows[i] = [v/scale for v in rows[i]]
        for k in range(size):
            if k != i:
                weight = rows[k][i]
                rows[k] = [u-weight*v for u, v in zip(rows[k], rows[i], strict=True)]
    return [r[-1] for r in rows]


def logistic(samples, outcomes, width):
    need(width in (2, 8))
    x = [(1., *(v/1000 for v in trial.values[:width])) for trial in samples]
    cols = list(zip(*x, strict=True))
    n, hits = len(outcomes), sum(outcomes)
    need(0 < hits < n == len(x))
    coefficients = [log(hits/(n-hits))] + [0.]*width
    for _ in range(40):
        prob = [_sigmoid(_dot(row, coefficients)) for row in x]
        error = [y-v for y, v in zip(outcomes, prob, strict=True)]
        grad = [_dot(column, error) - (4*coefficients[i] if i else 0.) for i, column in enumerate(cols)]
        if max(map(abs, grad)) < 1e-9:
            return tuple(round(v*UNIT) for v in coefficients)
        weight = [v*(1-v) for v in prob]
        matrix = []
        for i, column in enumerate(cols):
            wx = [a*b for a, b in zip(weight, column, strict=True)]
            matrix.append([_dot(wx, c)+(4 if i == j and i else 0) for j, c in enumerate(cols)])
        step = _solve(matrix, grad)
        shrink = max(1., max(map(abs, step))/2)
        coefficients = [a+b/shrink for a, b in zip(coefficients, step, strict=True)]
    raise ValueError("score equations did not converge")


def _quantize(probability):
    if isinstance(probability, Fraction):
        value = p.scaled(probability.numerator, probability.denominator)
    else:
        value = int(probability*1000 + 0.5)
    return max(10, min(990, value))


def _predict(coef, point):
    raw = (1000, *point.values[:len(coef)-1])
    linear = sum(t*x for t, x in zip(coef, raw, strict=True))
    return _quantize(_sigmoid(linear / (1000*UNIT)))


@dataclass(frozen=True, slots=True)
class Reference:
    basic: tuple
    rich: tuple
    bands: tuple
    hits: int
    count: int
    paired: int

    def __post_init__(self):
        need(type(self.hits) is int and type(self.count) is int and 0 < self.hits < self.count)
        need(self.count % 8 == 0 and type(self.paired) is int and 0 <= self.paired <= self.hits*7)
        need(type(self.basic) is tuple and type(self.rich) is tuple and len(self.basic) == 3 and len(self.rich) == 9)
        need(all(type(x) is int for x in (*self.basic, *self.rich)))
        need(type(self.bands) is tuple and len(self.bands) == 4 and
             all(type(a) is int and type(b) is int and 0 <= a <= b for a, b in self.bands))
        need(sum(a for a, _ in self.bands) == self.hits and sum(b for _, b in self.bands) == self.count)

    @property
    def mean(self):
        return Fraction(self.hits + 1, self.count + 2)

    @property
    def prior(self):
        rate = Fraction(self.hits, self.count)
        both = Fraction(self.paired, 7*self.count)
        rho = (both-rate**2)/(rate*(1-rate))
        rho = max(Fraction(1, 65), min(Fraction(4, 5), rho))
        return (1-rho)/rho

    def case(self, point):
        n, m = self.bands[point.band]
        b = _quantize((n + 16*self.mean)/(m+16))
        return q.Case(_predict(self.basic, point), _predict(self.rich, point),
                      b, _quantize(self.mean), point.values)

    def sequential(self, previous, *, empirical):
        need(type(previous) is tuple and len(previous) <= 4 and type(empirical) is bool)
        need(all(type(v) is int and v in (0, 1) for v in previous))
        k = self.prior if empirical else Fraction(2)
        return _quantize((sum(previous) + k*self.mean)/(len(previous)+k))

    def describe(self):
        return dict(basic=self.basic, rich=self.rich, bands=self.bands, hits=self.hits,
                    count=self.count, paired=self.paired, strength=(self.prior.numerator, self.prior.denominator))


def fit(panels):
    x, y, paired = [], [], 0
    for points, truth in panels:
        need(len(points) == len(truth) == 8)
        need(all(type(v) is Features for v in points) and all(type(v) is int and v in (0, 1) for v in truth))
        x.extend(points)
        y.extend(truth)
        paired += sum(truth)*(sum(truth)-1)
    stratified = [[b for a, b in zip(x, y, strict=True) if a.band == i] for i in range(4)]
    return Reference(logistic(x, y, 2), logistic(x, y, 8),
                     tuple((sum(v), len(v)) for v in stratified), sum(y), len(y), paired)


def references(reference, cases, known):
    """Produce all five time-ordered series without a parameter for terminal outcomes."""
    need(type(reference) is Reference and len(cases) == 8 and all(type(x) is q.Case for x in cases))
    need(type(known) is tuple and len(known) == 4 and all(type(v) is int and v in (0, 1) for v in known))
    direct = tuple(tuple(getattr(x, prop) for x in cases) for prop in ("base", "rich", "grouped"))
    updates = tuple(tuple(reference.sequential(known[:min(i, 4)], empirical=k) for i in range(8))
                    for k in (False, True))
    return direct + updates


def decision_table(predictions, indices, prefix):
    n = len(prefix)
    need(type(prefix) is tuple and 1 <= n <= 4)
    end = n+1 if n < 4 else 8
    tracks = tuple(q.Track(predictions[k][:n], predictions[k][n:end]) if k is not None else None
                   for k in indices)
    return q.Menu(tracks, prefix)


def path(series, known, rotation):
    """A comparison path determined entirely by observed support losses and position."""
    need(len(known) == 4 and len(series) == 5 and all(len(v) == 8 for v in series))
    need(type(rotation) is int and 0 <= rotation < 4)
    history = (0,)
    states = []
    sequence = (0, *tuple(1+(t+rotation) % 4 for t in range(4)))
    for turn in range(1, 5):
        positions = q.positions(history, turn)
        indices = tuple(sequence[k] if k is not None else None for k in positions)
        menu = decision_table(series, indices, known[:turn])
        chosen = menu.empirical()
        states.append((indices, menu, chosen))
        history = p.transition(history, turn, chosen)
    return tuple(states)
