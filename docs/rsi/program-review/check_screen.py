"""Independent development screen from anonymous paired menu outcomes.

Visibility uses the supplied report hashes. This check neither regenerates
the author displays nor authenticates the hashes against their inputs.
"""

from collections import Counter
from fractions import Fraction


_DEN = 48 * 6_000_000**2
_THRESHOLD = _DEN // 10_000


def _need(ok):
    if not ok:
        raise ValueError("Inconsistent development screen")


def _vector(x, n, lo, hi):
    _need(type(x) is tuple and len(x) == n)
    _need(all(type(v) is int and lo <= v <= hi for v in x))


def _visible(reports):
    _need(type(reports) is list and len(reports) == 4)
    for pair in reports:
        _need(type(pair) is list and len(pair) == 2)
        _need(all(type(s) is str and len(s) == 64 and
                  all(c in "0123456789abcdef" for c in s) for s in pair))
    return all(a != b for a, b in reports)


def _winners(losses):
    return {role for role, value in enumerate(losses) if value == min(losses)}


def _verify(waves, flow, record):
    sizes = flow["sizes"]
    _need(len(waves) == 4 and len(sizes) == 8)
    _need(all(type(x) is int and x >= 0 for x in (*sizes, flow["support"])))
    n = sum(sizes[:4])
    _need(n > 0)
    seen = {k: [set() for _ in range(3)] for k in ("win", "harm", "exercised")}
    different, changed = set(), set()
    distinct = Counter()
    totals = [0] * 5
    for wave, (real, rotated) in enumerate(waves):
        _need(len(real) == len(rotated) == sizes[wave])
        for j, (group, altered) in enumerate(zip(real, rotated, strict=True)):
            _need(len(group) == len(altered) == 18)
            journal = (wave, j)
            for case, donor in zip(group, altered, strict=True):
                _vector(case.features, 10, -1_000_000, 1_000_000)
                _vector(donor.features, 10, -1_000_000, 1_000_000)
                _need(case.features == donor.features)
                # The initial judge sees only two rounded audit gains.
                a, r = case.features[:2]
                choice = 0 if max(a, r) <= 0 else (1 if a >= r else 2)
                loss = case.losses
                for values in (loss, donor.losses):
                    _vector(values, 3, 0, _DEN)
                if _winners(loss) != _winners(donor.losses):
                    changed.add(journal)
                distinct[len(set(loss))] += 1
                order = sorted(range(3), key=loss.__getitem__)
                best, next_best, last = order
                low = loss[best]
                if low < loss[last]:
                    different.add(journal)
                if loss[next_best] - low >= _THRESHOLD:
                    seen["win"][best].add(journal)
                # The historical key 'harm' counts regret for every action.
                # Exercised switch harm instead compares only to retaining.
                for k, value in enumerate(loss):
                    if value - low >= _THRESHOLD:
                        seen["harm"][k].add(journal)
                    totals[k] += value
                reference = loss[0] if choice else low
                if loss[choice] - reference >= _THRESHOLD:
                    seen["exercised"][choice].add(journal)
                totals[3] += loss[choice]
                totals[4] += low

    cases = n * 18
    losses = [Fraction(v, _THRESHOLD * cases) for v in totals]
    room = min(losses[:4]) - losses[4]
    counts = {k: list(map(len, sets)) for k, sets in seen.items()}
    checks = dict(support=flow["support"] >= 20,
                  development=all(m >= 16 for m in sizes[:4]),
                  evaluation=sum(sizes[4:]) >= 64,
                  rotated=len(changed) >= 16, visible=_visible(record["reports"]),
                  room=room >= 1)
    checks.update({f"{k}_{i}": count >= 8 for k, row in counts.items()
                   for i, count in enumerate(row)})
    fields = dict(journals=n, cases=cases, variable=len(different), changed=len(changed))
    for k, value in fields.items():
        _need(type(record[k]) is int and record[k] == value)
    _need(record["counts"] == counts)
    _need(all(type(v) is int for row in record["counts"].values() for v in row))
    _need(record["distinct"] == [distinct[i] for i in range(4)])
    _need(all(type(v) is int for v in record["distinct"]))
    _need(record["checks"].keys() == checks.keys())
    _need(all(record["checks"][k] is v for k, v in checks.items()))
    _need(record["advance"] is all(checks.values()))
    _need(type(record["losses"]) is list and len(record["losses"]) == 5)
    for actual, expected in zip([*record["losses"], record["room"]],
                                [*losses, room], strict=True):
        _need(type(actual) in (int, float) and actual == round(float(expected), 9))


def check(waves, flow, record):
    """Validate the support counts and eligibility. Ignore ancillary comparisons."""
    try:
        _verify(waves, flow, record)
    except (AttributeError, KeyError, IndexError, TypeError, OverflowError) as exc:
        raise ValueError("Malformed development screen") from exc
