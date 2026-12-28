"""Independent in-memory check of the two released word forecasts."""

from fractions import Fraction
from hashlib import sha256
from math import exp, fsum, sqrt


def _need(valid):
    if not valid:
        raise ValueError("Inconsistent forecast panel")


def _hash(text):
    return sha256(text.encode("utf-8")).digest()


def _probability(margin):
    if margin < 0:
        odds = exp(margin)
        return odds / (1.0 + odds)
    return 1.0 / (1.0 + exp(-margin))


def _fit(rows, endpoint):
    # Store an actual coefficient and the cumulative decay at its last
    # update. Apply skipped decay factors only when that word reappears.
    state = {}
    decay, bias = 1.0, 0.0

    def value(key):
        if key not in state:
            return 0.0
        weight, stamp = state[key]
        return weight * (decay / stamp)

    for epoch in range(5):
        order = sorted(range(len(rows)), key=lambda i: _hash(f"{epoch}:{i}"))
        for step, i in enumerate(order, start=epoch * len(rows)):
            words, labels = rows[i]
            length = sqrt(len(words))
            old = [value(key) for key in words]
            p = _probability(bias + fsum(old) / length)
            rate = 0.2 / sqrt(1 + step / 1000)
            delta = rate * (labels[endpoint] - p)
            bias += delta
            shrink = 1.0 - rate / 1000
            decay *= shrink
            update = delta / length
            for key, before in zip(words, old, strict=True):
                state[key] = (before * shrink + update, decay)
            if decay < 1e-100:
                state = {key: (value(key), 1.0) for key in state}
                decay = 1.0

    def forecast(words):
        score = bias + fsum(value(key) for key in words) / sqrt(len(words))
        return round(1_000_000 * _probability(score))

    return forecast


def _selected(data, train, groups):
    fitting = set(train)
    _need(fitting and len(fitting) == len(train))
    wanted = fitting.copy()
    for group in groups.values():
        _need(type(group) in (tuple, list))
        for key in group:
            _need(key not in wanted)
            wanted.add(key)
    selected = {}
    for row, payload in data:
        key = row["i"]
        if key not in wanted:
            continue
        _need(key not in selected and type(payload) in (list, tuple) and len(payload) == 2)
        words, flags = payload
        _need(type(words) is list and words and type(flags) is list)
        previous = -1
        for word in words:
            _need(type(word) is int and previous < word < 2**32)
            previous = word
        _need(len(flags) == (3 if key in fitting else 2))
        _need(all(type(y) is int and y in (0, 1) for y in flags))
        selected[key] = (words, flags)
    _need(selected.keys() == wanted)
    return selected


def _match(actual, expected):
    # JSON integer identity matters, in particular for binary labels.
    _need(type(actual) is list and all(type(x) is int for x in actual))
    _need(actual == expected)


def check(data, train, groups, panel):
    """Verify the anonymous panel in place. Never inspect unselected payloads."""
    try:
        _need(type(groups) is dict and type(train) in (list, tuple))
        _need(type(panel) is dict and set(panel) == {"prior", "waves"})
        rows = _selected(data, train, groups)
        fitted = [rows[key] for key in train]
        counts = [sum(labels[k] for _, labels in fitted) for k in range(2)]
        _need(all(0 < n < len(train) for n in counts))
        _match(panel["prior"], [round(Fraction(n * 1_000_000, len(train))) for n in counts])
        waves = panel["waves"]
        _need(type(waves) is list and len(waves) == 4)
        eligible = [j for j in groups if len(groups[j]) >= 16]
        eligible.sort(key=lambda j: _hash("adapt-wave/" + j))
        models = [_fit(fitted, k) for k in range(2)]
        for offset, wave in enumerate(waves):
            assigned = eligible[offset::4]
            _need(type(wave) is list and len(wave) == len(assigned))
            for key, entry in zip(assigned, wave, strict=True):
                _need(type(entry) is list and len(entry) == 2)
                sample = [rows[i] for i in groups[key][:16]]
                for k, pair in enumerate(entry):
                    _need(type(pair) is list and len(pair) == 2)
                    _match(pair[0], [models[k](words) for words, _ in sample])
                    _match(pair[1], [labels[k] for _, labels in sample])
    except (KeyError, IndexError, TypeError, AttributeError, OverflowError) as exc:
        raise ValueError("Malformed forecast inputs") from exc
