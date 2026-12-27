"""Scalar point estimates for PRECISION.md using the seven-year development data."""
from collections import Counter, defaultdict, namedtuple
from functools import lru_cache
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from itertools import accumulate
import json
from math import lcm
from pathlib import Path


BASE = Path(__file__).resolve().parent.parent
OLD = BASE / "venue-editor"
spec = spec_from_file_location("_old_bank", BASE / "opportunity-pilot" / "check_exposure.py")
old = module_from_spec(spec)
spec.loader.exec_module(old)
SEAL = "0e9ff4f18da7895f67ad2c32e12c35c397954f3974e30af9fa9eb975f580d401"
Offer = namedtuple("Offer", "source slot a b c_pair x y reference")


def _read(name, fingerprint):
    raw = (OLD / name).read_bytes().replace(b"\r\n", b"\n")
    if sha256(raw).hexdigest() != fingerprint:
        raise ValueError("Unexpected input " + name)
    return json.loads(raw)


def _cell(left, right):
    return (left + right > 0, abs(left + right) > abs(left - right))


def _groups(data, bank, order):
    """Compute each journal increment once per offer, with equal predictor weights."""
    counts = data["blocks"]
    starts = list(accumulate(counts, initial=0))
    predictors = [data["statistics"][name] for name in ("adjusted", "title")]
    if len(counts) != 360 or min(counts) < 1 or any(len(x) != starts[-1] for x in predictors):
        raise ValueError("Incomplete development statistics")
    programs = {key: json.loads(key) for pair in bank for key in pair}

    @lru_cache(None)
    def value(key, j):
        return sum(old.scalar.evaluate(programs[key], rows[i])[3]
                   for rows in predictors for i in range(starts[j], starts[j+1]))

    def increment(parent, child, j):
        return round((value(child, j) - value(parent, j)) / (8 * counts[j]))

    def group(position, sources):
        journals = order[6 * (position - 1):6 * position]
        for pair, (slot, source, _) in bank.items():
            if source not in sources:
                continue
            l, r, u, v, c1, c2 = [increment(*pair, j) for j in journals]
            a, b = l + r, u + v
            act = "R" if a <= 0 else ("A" if a + b > 0 else "W")
            yield Offer(source, slot, a, b, (c1, c2), _cell(l, r), _cell(u, v), act)
    return group


def _permute(examples, seed, position, k):
    def sortkey(row):
        raw = f"{seed}|reset-precision-v1|{position}|{k}|{row.slot}"
        return sha256(raw.encode()).digest()
    strata = defaultdict(list)
    for row in examples:
        strata[row.source, row.reference].append(row)
    for rows in strata.values():
        ordered = sorted(rows, key=sortkey)
        for i, row in enumerate(ordered):
            yield row._replace(c_pair=ordered[(i + 1) % len(ordered)].c_pair)


def _fit(examples, conditional):
    if examples is None:
        return lambda row: row.reference
    trial, keep = Counter(), Counter()
    for row in examples:
        c = sum(row.c_pair)
        if conditional:
            trial[row.x] += row.b + c * (row.a + row.b > 0)
            keep[row.x, row.y] += c
        else:
            trial[None] += row.b + c
            keep[None] += c

    def vote(row):
        if 16 * row.a + trial[row.x if conditional else None] <= 0:
            return "R"
        adjustment = keep[(row.x, row.y) if conditional else None]
        return "A" if 4 * (row.a + row.b) + adjustment > 0 else "W"
    return vote


def _pay(action, b, c):
    return 0 if action == "R" else b + c * (action == "A")


def _mistake(action, c):
    return c < 0 if action == "A" else c > 0


def _panel(group, seed, start, update_sources, score_sources):
    cases = [row for g in range(start + 12, start + 29) for row in group(g, score_sources)]
    counts = Counter(row.source for row in cases)
    if set(counts) != set(score_sources):
        raise ValueError("Missing scoring source")
    # Keep the entire sum integral. Equal weight per source, then per case within source.
    common = lcm(*counts.values())
    weights = {s: common // n for s, n in counts.items()}
    scale = common * len(counts) * 400000
    reference = 0
    for row in cases:
        c = sum(row.c_pair)
        best = max(0, row.b, row.b + c)
        reference += weights[row.source] * (best - _pay(row.reference, row.b, c))
    result = dict(reference=reference / scale)
    for rule in ("pooled", "conditional"):
        conditional = rule == "conditional"
        corrected, introduced = Counter(), Counter()
        intact = shuffled = absent = 0
        empty = _fit(None, conditional)
        for g in range(start, start + 12):
            records = list(group(g, update_sources))
            aligned = _fit(records, conditional)
            alternatives = [_fit(_permute(records, seed, g, k), conditional) for k in range(1, 17)]
            for row in cases:
                weight = weights[row.source]
                b, c, act = row.b, sum(row.c_pair), row.reference
                initial = _pay(act, b, c)
                revised = aligned(row)
                intact += weight * (_pay(revised, b, c) - initial)
                absent += weight * (_pay(empty(row), b, c) - initial)
                shuffled += weight * sum(_pay(f(row), b, c) - initial for f in alternatives)
                if _mistake(act, c) != _mistake(revised, c):
                    losses = corrected if _mistake(act, c) else introduced
                    losses[act] += weight * abs(c)
        if absent or (not conditional and shuffled != 16 * intact):
            raise ValueError("Feedback control invariant failed")
        denominator = scale * 12
        result[rule] = dict(U=intact / denominator, P=shuffled / (16 * denominator),
                            Z=absent / denominator, D=(16 * intact - shuffled) / (16 * denominator),
                            corrected={a: corrected[a] / denominator for a in "RWA"},
                            introduced={a: introduced[a] / denominator for a in "RWA"})
    return result


def compute():
    seal = _read("sealed.json", SEAL)
    plan = _read("registration.json", seal["registration.json"])
    ledger = _read("ledger.json", seal["ledger.json"])
    data = _read("development.json", plan["sources"]["docs/rsi/venue-editor/development.json"])
    seed = plan["seed"]
    def order(label, values):
        return sorted(values, key=lambda n: sha256(f"{seed}|opportunity-v1|{label}|{n}".encode()).digest())
    sources = order("source", range(1, 13))
    bank, summary = old._bank(ledger, sources)
    if len(bank) != 235 or len(summary["failures"]) != 9:
        raise ValueError("Unexpected offer coverage")
    group = _groups(data, bank, order("journal", range(360)))
    return dict(one=_panel(group, seed, 1, sources[:4], sources[4:8]),
                two=_panel(group, seed, 30, sources[:4], sources[8:]))


if __name__ == "__main__":
    print(json.dumps(compute(), indent=2, allow_nan=False))
