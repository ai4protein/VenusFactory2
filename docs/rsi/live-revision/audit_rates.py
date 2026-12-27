"""Independent, in-memory calendar and probability audit for LAG_PROTOCOL.md.

Reconstruct every forecast before scoring its target. Public sums can confirm
aggregate consistency but cannot identify permutations with identical moments.
"""
from collections import Counter, defaultdict
from datetime import date, timedelta
from fractions import Fraction as Q
from hashlib import sha256
from itertools import combinations
import json
import re


MILLION = 1_000_000
START = date(2022, 1, 1)
WEEK = timedelta(days=7)
PAIRS = tuple(combinations(range(5), 2))


def _check(ok, label):
    if not ok:
        raise ValueError("Rate audit failed at " + label)


def _wire(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()


def _date(value):
    try:
        day = date.fromisoformat(value)
    except (ValueError, TypeError):
        raise ValueError("Invalid date") from None
    _check(day.isoformat() == value, "calendar date")
    return day


def _calendar(rows, panels):
    """Derive the largest feasible partition without consulting any index date."""
    schedule = {START+timedelta(days=i): 0 for i in range(37)}
    for t in range(20):
        for day in range(45+16*t, 53+16*t):
            schedule[START+timedelta(days=day)] = t+1
    records, ranks, planned = {}, {}, []
    for row in rows:
        number, venue, stamp = row["number"], row["venue"], _date(row["date"])
        _check(type(number) is str and re.fullmatch("[1-9][0-9]{0,10}", number)
               and number not in records, "unique number")
        _check(stamp.year == 2022 and type(venue) is str and venue.isascii() and venue.strip(),
               "publication cohort")
        records[number] = (stamp, venue, row)
        if stamp in schedule:
            if venue not in ranks:
                raw = sha256(("lag-panel-v1/"+venue).encode("ascii")).digest()
                ranks[venue] = int.from_bytes(raw, "big")
            planned.append((number, ranks[venue], schedule[stamp]))
    for k in (16, 12, 8, 6, 4, 2, 1):
        buckets = [[[] for _ in range(21)] for _ in range(k)]
        for number, code, t in planned:
            buckets[code % k][t].append(number)
        if all(len(group[0]) >= 12 and all(len(b) >= 2 for b in group[1:]) for group in buckets):
            expected = tuple(tuple(tuple(sorted(b, key=int)) for b in p) for p in buckets)
            _check(panels == expected, "blind journal assignment or window order")
            return records
    raise ValueError("Insufficient calendar support for a scored panel")


def _interval(indexed, published):
    if indexed < published:
        return "before"
    if indexed == published:
        return "same"
    if indexed <= published+WEEK:
        return "one_to_seven"
    if indexed <= published+timedelta(days=90):
        return "eight_to_ninety"
    return "later"


def _ppm(value):
    """Round by quotient and remainder, breaking exact half ties toward even."""
    n, r = divmod(value.numerator*MILLION, value.denominator)
    return n+int(2*r > value.denominator or (2*r == value.denominator and n % 2))


def _correlation(by_journal, q):
    # Count ordered pairs as late/late, on-time/on-time or discordant.
    ll = oo = discordant = 0
    for labels in by_journal.values():
        late = sum(labels)
        ontime = len(labels)-late
        ll += late*(late-1)
        oo += ontime*(ontime-1)
        discordant += 2*late*ontime
    pairs = ll+oo+discordant
    if not pairs:
        return Q()
    covariance = ll*(1-q)**2 + oo*q**2 - discordant*q*(1-q)
    return min(Q(1), max(Q(), covariance/(pairs*q*(1-q))))


def _forecast(history, losses, inputs):
    """Rebuild distributions from prior batches alone. Inputs carry no outcomes."""
    by_journal, by_day = defaultdict(list), defaultdict(list)
    late = n = 0
    for batch in history:
        for venue, weekday, y in batch:
            by_journal[venue].append(y)
            by_day[weekday].append(y)
            late += y
            n += 1
    q = (late+Q(1, 2))/(n+1)
    recent = [y for batch in history[-2:] for _, _, y in batch]
    short = (sum(recent)+4*q)/(len(recent)+4)
    rho = _correlation(by_journal, q)
    venues = {k: (len(v), sum(v)) for k, v in by_journal.items()}
    weekdays = {k: (len(v), sum(v)) for k, v in by_day.items()}
    selector = losses.index(min(losses))
    forecasts = []
    for venue, weekday in inputs:
        j, h = venues.get(venue, (0, 0))
        nday, kday = weekdays.get(weekday, (0, 0))
        week = (kday+8*q)/(nday+8)
        # Equivalent posterior parameterized by correlation, including rho=1.
        eb = (rho*h+(1-rho)*q)/(rho*j+1-rho) if j else q
        values = (q, (h+4*q)/(j+4), week, short, (h+4*week)/(j+4))
        forecasts.append(tuple(map(_ppm, (*values, values[selector], eb))))
    return forecasts


def _score(predictions, labels, published, losses, name):
    """Check each raw control and every operational blend against direct scores."""
    errors = [0]*7
    products = [0]*10
    mixes = [0]*16
    for pred, y in zip(predictions, labels, strict=True):
        residual = [v-MILLION*y for v in pred]
        for i, v in enumerate(residual):
            errors[i] += v*v
        for i, (a, b) in enumerate(PAIRS):
            products[i] += residual[a]*residual[b]
        for mask in range(16):
            combined = sum(residual[j+1] if mask & (1 << j) else residual[0] for j in range(4))
            mixes[mask] += combined**2
    distances = [errors[i]+errors[j]-2*t for (i, j), t in zip(PAIRS, products, strict=True)]
    expected = dict(n=len(predictions), errors=errors, distances=distances)
    _check(_wire(published) == _wire(expected), name+" totals")
    # Independently decode each weighted quadratic form, including the fixed
    # mixture (15), from the published errors and pairwise distances.
    e = published["errors"]
    for mask, direct in enumerate(mixes):
        weights = [4-mask.bit_count()]+[(mask >> j) & 1 for j in range(4)]
        diagonal = sum(w*w*e[i] for i, w in enumerate(weights))
        cross = sum(weights[i]*weights[j]*(e[i]+e[j]-d) for (i, j), d in
                    zip(PAIRS, published["distances"], strict=True))
        _check(diagonal+cross == direct, name+" mixed prediction")
    for i in range(5):
        losses[i] += errors[i]


def _audit(rows, panels, bank, info):
    records = _calendar(rows, panels)
    _check(type(bank) is dict and set(bank) == {"allocation", "all_dates", "included_dates", "panels"}
           and re.fullmatch("[0-9a-f]{64}", bank["allocation"]), "public fields")
    if info is not None:
        _check(bank["allocation"] == sha256(_wire(info)).hexdigest(), "allocation commitment")
    _check(type(bank["panels"]) is list and len(bank["panels"]) == len(panels), "panel count")
    included, all_dates = Counter(), Counter()
    initial = predicted = 0
    for p, (panel, output) in enumerate(zip(panels, bank["panels"], strict=True)):
        _check(type(output) is dict and set(output) == {"observed", "windows"}
               and type(output["windows"]) is list and len(output["windows"]) == 20, "panel fields")
        history, losses, observed = [], [0]*5, []
        deadline = None
        for t, batch in enumerate(panel):
            entries = [records[k] for k in batch]
            earliest = min(stamp for stamp, _, _ in entries)
            _check(deadline is None or deadline < earliest, "unresolved history")
            inputs = [(venue, stamp.weekday()) for stamp, venue, _ in entries]
            if t:
                frozen = _forecast(history, losses, inputs)
                predicted += len(inputs)
            else:
                initial += len(inputs)
            # Reveal the entire current batch only once its forecasts are fixed.
            labels = []
            for stamp, _, raw in entries:
                indexed = _date(raw["indexed"])
                included[_interval(indexed, stamp)] += 1
                labels.append(int(indexed > stamp+WEEK))
            if t:
                _score(frozen, labels, output["windows"][t-1], losses, f"panel {p}, window {t}")
            observed.append([len(labels), sum(labels)])
            history.append([(j, w, y) for (j, w), y in zip(inputs, labels, strict=True)])
            deadline = max(stamp for stamp, _, _ in entries)+WEEK
        _check(_wire(observed) == _wire(output["observed"]), "batch counts")
    # Waiting-day labels occur only in this retrospective diagnostic.
    for stamp, _, row in records.values():
        all_dates[_interval(_date(row["indexed"]), stamp)] += 1
    _check(_wire(included) == _wire(bank["included_dates"])
           and _wire(all_dates) == _wire(bank["all_dates"]), "interval totals")
    return dict(panels=len(panels), windows=20*len(panels), initial=initial, predicted=predicted,
                waiting=len(records)-initial-predicted, allocation_checked=info is not None)


def verify(rows, panels, bank, *, info=None):
    """Verify the frozen bank. Supply lag_panel.allocate's second output to bind its digest."""
    try:
        return _audit(rows, panels, bank, info)
    except (TypeError, KeyError, IndexError, ZeroDivisionError, OverflowError) as exc:
        raise ValueError("Malformed rate audit input") from exc
