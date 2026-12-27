"""Independent audit of statistical proposals above the empirical Bayes forecast.

The public interface checks published offers, nomination rules and attribution
identities. Only the row-level interface reconstructs the four extensions and
checks which records belong to a stratum or an influential journal.
"""
from collections import Counter, defaultdict
from datetime import date
from fractions import Fraction as Q
from hashlib import sha256
import json

import audit_rates


NAMES = ("q", "journal", "weekday", "recent", "combined", "jeffreys", "half", "double", "day_prior")
STARTS = (4, 8, 12, 16)
SCORED = (6, 7, 10, 11, 14, 15, 18, 19)
DATES = {"negative": "before", "same": "same", "week": "one_to_seven",
         "to90": "eight_to_ninety", "later": "later"}
UNIT = 10**8


def _check(ok, label):
    if not ok:
        raise ValueError("Supply audit failed at " + label)


def _wire(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()


def _fraction(text):
    _check(type(text) is str, "fraction type")
    value = Q(text)
    _check(str(value) == text, "noncanonical fraction")
    return value


def _trial(panel, start, limit):
    x, y, b, c = panel[start:start+4]
    # A refusal and two possible outcomes for each full-weight alternative.
    feasible = [Q()]
    candidate = None
    margin = Q()
    for j in range(limit):
        feasible.extend((b[j]/2, (b[j]+c[j])/2))
        if x[j]+y[j] > margin:
            candidate, margin = j, x[j]+y[j]
    action, name, gain = "R", None, Q()
    if candidate is not None:
        name = NAMES[candidate]
        if b[candidate] > -margin:
            action, gain = "A", (b[candidate]+c[candidate])/2
        else:
            action, gain = "W", b[candidate]/2
    return dict(action=action, candidate=name, gain=str(gain), oracle=str(max(feasible)))


def _counts(cells):
    values = [Q(cell["gain"]) for cell in cells]
    return dict(positive=sum(v > 0 for v in values), negative=sum(v < 0 for v in values),
                possible=sum(Q(c["oracle"]) > 0 for c in cells))


def _summary(offers, width):
    cells = [[_trial(panel, start, width) for start in STARTS] for panel in offers]
    by_panel = [_counts(p) for p in cells]
    by_wave = [_counts([panel[i] for panel in cells]) for i in range(4)]
    all_cells = [cell for panel in cells for cell in panel]
    feasible = (min(item["possible"] for item in by_wave) >= 3 and
                min(min(item["negative"], item["positive"]) for item in by_panel+by_wave) > 0)
    averages = {k: str(sum(Q(c[k]) for c in all_cells)/16) for k in ("gain", "oracle")}
    return dict(cells=cells, panels=by_panel, waves=by_wave, overall=_counts(all_cells),
                feasible=feasible, **averages)


def _public_components(bank, data, total):
    _check(type(data) is dict and set(data) == {"previous", "lag", "total", "journals",
                                                "largest", "without_largest"}, "attribution fields")
    scored = [p["observed"][i+1] for p in bank["panels"] for i in SCORED]
    n, late = (sum(v[j] for v in scored) for j in (0, 1))
    _check(_fraction(data["total"]) == total, "attribution total")
    for key, groups in (("previous", {"none", "one", "2-4", "5+"}), ("lag", set(DATES))):
        values = data[key]
        _check(type(values) is dict and values.keys() <= groups, "strata")
        subtotal, count = Q(), 0
        for label, item in values.items():
            _check(type(item) is dict and set(item) == {"records", "gain"}
                   and type(item["records"]) is int and item["records"] > 0, "stratum fields")
            value = _fraction(item["gain"])
            if label == "none":
                _check(value == 0, "unseen journal advantage")
            if key == "lag":
                _check(item["records"] <= bank["included_dates"].get(DATES[label], 0),
                       "interval coverage")
            subtotal += value
            count += item["records"]
        _check(count == n and subtotal == total, key+" decomposition")
    _check(sum(data["lag"].get(k, {}).get("records", 0) for k in ("to90", "later")) == late,
           "scored late count")
    journals = data["journals"]
    largest, remainder = map(_fraction, (data["largest"], data["without_largest"]))
    _check(type(journals) is int and 4 <= journals <= n and largest+remainder == total
           and abs(remainder) <= (journals-1)*abs(largest), "journal removal")
    # A whole journal belongs to one panel. Its absolute contribution cannot
    # exceed the larger of that panel's total weighted q and EB losses.
    bound = max(sum(Q(p["windows"][i]["errors"][j], p["windows"][i]["n"]*UNIT*32)
                    for i in SCORED) for p in bank["panels"] for j in (0, 6))
    _check(abs(largest) <= bound, "single journal influence")
    return n


def _public_history(panel):
    """Validate forecasts which are determined by public counts or past scores."""
    observed = panel["observed"]
    for i, batch in enumerate(observed):
        _check(type(batch) is list and len(batch) == 2 and all(type(v) is int for v in batch)
               and batch[0] >= (2 if i else 12) and 0 <= batch[1] <= batch[0], "observed counts")
    past = [0]*5
    for i, raw in enumerate(panel["windows"], 1):
        n, hits = observed[i]
        count = sum(r[0] for r in observed[:i])
        positive = sum(r[1] for r in observed[:i])
        q = Q(2*positive+1, 2*count+2)
        short = observed[max(0, i-2):i]
        recent = (sum(r[1] for r in short)+4*q)/(sum(r[0] for r in short)+4)
        baseline, last_two = audit_rates._ppm(q), audit_rates._ppm(recent)
        e = raw["errors"]
        for j, v in ((0, baseline), (3, last_two)):
            _check(e[j] == hits*(1_000_000-v)**2+(n-hits)*v*v, "count-based forecast")
        _check(raw["distances"][2] == n*(baseline-last_two)**2, "recent contrast")
        _check(e[5] == e[past.index(min(past))], "past-loss selector")
        past = [a+b for a, b in zip(past, e[:5], strict=True)]


def _public(bank, results):
    _check(type(results) is dict and set(results) == {"source", "offers", "unconditional",
                                                      "comparisons", "explanation"}, "fields")
    _check(results["source"] == sha256(_wire(bank)).hexdigest(), "source")
    _check(type(bank["panels"]) is list and type(results["offers"]) is list
           and len(bank["panels"]) == len(results["offers"]) == 4, "panel count")
    offers = []
    for panel, projected in zip(bank["panels"], results["offers"], strict=True):
        _check(type(projected) is list and len(panel["windows"]) == len(projected) == 20
               and len(panel["observed"]) == 21, "panel shape")
        block = []
        for t, (raw, row) in enumerate(zip(panel["windows"], projected, strict=True)):
            n, e = raw["n"], raw["errors"]
            _check(type(n) is int and n >= 2 and n == panel["observed"][t+1][0]
                   and len(e) == 7 and all(type(v) is int and 0 <= v <= n*10**12 for v in e),
                   "original statistics")
            _check(type(row) is list and len(row) == 9, "offer count")
            values = list(map(_fraction, row))
            for j, gain in enumerate(values):
                error = e[6]-gain*n*UNIT
                _check(error.denominator == 1 and 0 <= error <= n*10**12, "implied error")
                if j < 5:
                    _check(error == e[j], "original offer")
            block.append(values)
        _public_history(panel)
        offers.append(block)
    scores = {name: str(sum(p[i][j] for p in offers for i in SCORED)/32)
              for j, name in enumerate(NAMES)}
    _check(_wire(results["unconditional"]) == _wire(scores), "unconditional gains")
    comparisons = dict(old=_summary(offers, 5), enriched=_summary(offers, 9))
    _check(_wire(results["comparisons"]) == _wire(comparisons), "nominations or feasibility")
    return _public_components(bank, results["explanation"], -Q(scores["q"]))


def _extension(history, inputs):
    """Reconstruct correlation using squared journal sums less diagonal terms."""
    days, journals = defaultdict(list), defaultdict(list)
    for past in history:
        for key, day, outcome in past:
            days[day].append(outcome)
            journals[key].append(outcome)
    stats = {key: (len(v), sum(v)) for key, v in journals.items()}
    weekdays = {day: (len(v), sum(v)) for day, v in days.items()}
    n, hits = (sum(s[i] for s in stats.values()) for i in (0, 1))
    q = Q(2*hits+1, 2*n+2)
    a, d = q.numerator, q.denominator
    covariance = pairs = 0
    for size, k in stats.values():
        covariance += (k*d-size*a)**2 - k*(d-a)**2 - (size-k)*a*a
        pairs += size*(size-1)
    rho = min(Q(1), max(Q(), Q(covariance, pairs*a*(d-a)))) if pairs else Q()
    output = []
    for venue, day in inputs:
        m, h = stats.get(venue, (0, 0))
        size, k = weekdays.get(day, (0, 0))
        prior = (k+8*q)/(size+8)
        if m:
            def adjust(mu, multiplier):
                weight = multiplier*(1-rho)
                return (rho*h+weight*mu)/(rho*m+weight)

            forecasts = ((h+Q(1, 2))/(m+1), adjust(q, Q(1, 2)), adjust(q, 2), adjust(prior, 1))
        else:
            forecasts = (q, q, q, prior)
        output.append((tuple(audit_rates._ppm(x) for x in forecasts), m))
    return output


def _raw(rows, panels, results):
    records = {r["number"]: r for r in rows}
    counts = defaultdict(Counter)
    contributions = defaultdict(Counter)
    for p, panel in enumerate(panels):
        history, selector = [], [0]*5
        for i, batch in enumerate(panel):
            records_here = [records[k] for k in batch]
            inputs = [(r["venue"], date.fromisoformat(r["date"]).weekday()) for r in records_here]
            if i:
                original = audit_rates._forecast(history, selector, inputs)
                added = _extension(history, inputs)
            delays = [(date.fromisoformat(r["indexed"])-date.fromisoformat(r["date"])).days
                      for r in records_here]
            labels = [int(v > 7) for v in delays]
            history.append([(j, day, y) for (j, day), y in zip(inputs, labels, strict=True)])
            if not i:
                continue
            gains = [0]*9
            for idx, (before, (new, seen)) in enumerate(zip(original, added, strict=True)):
                y, eb = labels[idx]*1_000_000, before[6]
                for j, value in enumerate(before[:5]+new):
                    gains[j] += (eb-value)*(eb+value-2*y)
                    if j < 5:
                        selector[j] += (value-y)**2
                if i-1 in SCORED:
                    day = delays[idx]
                    lag = ("negative" if day < 0 else "same" if day == 0 else
                           "week" if day <= 7 else "to90" if day <= 90 else "later")
                    group = ("none", "one", "2-4", "5+")[int(seen > 0)+int(seen > 1)+int(seen > 4)]
                    impact = Q((before[0]-y)**2-(eb-y)**2, UNIT*32*len(batch))
                    for side, key in (("previous", group), ("lag", lag), ("journal", inputs[idx][0])):
                        counts[side][key] += 1
                        contributions[side][key] += impact
            expected = [str(Q(v, len(batch)*UNIT)) for v in gains]
            _check(results["offers"][p][i-1] == expected, f"panel {p} window {i} forecasts")
    for side in ("previous", "lag"):
        expected = {key: dict(records=count, gain=str(contributions[side][key]))
                    for key, count in counts[side].items()}
        _check(_wire(results["explanation"][side]) == _wire(expected), side+" attribution")
    by_journal = contributions["journal"]
    influential = min(by_journal, key=lambda j: (-abs(by_journal[j]), j))
    kept = sum(value for j, value in by_journal.items() if j != influential)
    detail = results["explanation"]
    _check(len(by_journal) == detail["journals"] and detail["largest"] == str(by_journal[influential])
           and detail["without_largest"] == str(kept), "journal influence")


def verify_public(bank, results):
    """Verify published identities. New forecasts and stratum membership need rows."""
    try:
        n = _public(bank, results)
        return dict(panels=4, windows=80, nominations=32, scored_records=n, row_replay=False)
    except (KeyError, TypeError, IndexError, ZeroDivisionError, OverflowError) as exc:
        raise ValueError("Malformed public supply data") from exc


def verify(rows, panels, bank, results):
    """Additionally reconstruct every offer, label stratum and journal contribution."""
    audit_rates.verify(rows, panels, bank)
    summary = verify_public(bank, results)
    _raw(rows, panels, results)
    return dict(summary, row_replay=True)
