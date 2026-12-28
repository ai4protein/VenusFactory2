"""Independently verify the anonymous review and held projections in memory."""

import survey  # Resolve the prior independent forecast implementation first.
from check_forecast import _fit
from fractions import Fraction
from hashlib import sha256


def _need(condition):
    if not condition:
        raise ValueError("Invalid review projection")


def _members(training, journals):
    # The upstream roster has already fixed training and within-journal
    # article order. Check collisions even among the discarded tails.
    _need(type(training) is list and training and type(journals) is dict)
    members = set(training)
    _need(len(members) == len(training))
    for ids in journals.values():
        _need(type(ids) is list)
        for key in ids:
            _need(key not in members)
            members.add(key)
    ordered = sorted((j for j in journals if len(journals[j]) >= 20),
                     key=lambda j: sha256(("judge-order/" + j).encode("ascii")).digest())
    cut = len(ordered) // 5
    return [ordered[:cut]] + [ordered[cut+i::8] for i in range(8)]


def _records(data, needed):
    selected = {}
    for row, payload in data:
        key = row["i"]
        if key not in needed:
            continue
        _need(key not in selected and type(payload) in (tuple, list) and len(payload) == 2)
        words, labels = payload
        _need(type(words) is list and words and type(labels) is list and len(labels) == 2)
        _need(all(type(x) is int and x in (0, 1) for x in labels))
        last = -1
        for word in words:
            _need(type(word) is int and last < word < 2**32)
            last = word
        selected[key] = payload
    _need(selected.keys() == needed)
    return selected


def _compare(values, expected):
    _need(type(values) is list and all(type(x) is int for x in values))
    _need(values == expected)


def check(data, training, journals, panel, held):
    """Check both endpoint predictions and labels. Emit no identifying details."""
    try:
        _need(type(panel) is dict and set(panel) == {"prior", "support", "waves"})
        _need(type(panel["waves"]) is list and len(panel["waves"]) == 4)
        _need(type(held) is list and len(held) == 4)
        assignment = _members(training, journals)
        needed = set(training)
        for group in assignment:
            for j in group:
                needed.update(journals[j][:20])
        records = _records(data, needed)
        fit = [records[key] for key in training]
        _compare(panel["prior"], [round(Fraction(sum(y[k] for _, y in fit) * 1_000_000,
                                                 len(fit))) for k in range(2)])
        models = [_fit(fit, k) for k in range(2)]
        outputs = [panel["support"], *panel["waves"], *held]
        for expected, actual in zip(assignment, outputs, strict=True):
            _need(type(actual) is list and len(actual) == len(expected))
            for j, entry in zip(expected, actual, strict=True):
                _need(type(entry) is list and len(entry) == 2)
                batch = [records[key] for key in journals[j][:20]]
                for k, pair in enumerate(entry):
                    _need(type(pair) is list and len(pair) == 2)
                    _compare(pair[0], [models[k](x) for x, _ in batch])
                    _compare(pair[1], [y[k] for _, y in batch])
    except (TypeError, KeyError, IndexError, AttributeError, OverflowError) as exc:
        raise ValueError("Malformed review projection") from exc
