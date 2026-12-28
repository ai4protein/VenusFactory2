"""Independent, post-decision audit of the fixed-parent writer comparisons.

All gains use the previous active program as the reference. Positive values
favor the alternative. Loss and gain summaries are in thousandths of mean
Brier loss, averaged equally across recent and own forecasts.
"""
from collections import Counter
from fractions import Fraction
from functools import cache
import json

from independent import independent


_ARMS = ("paired", "permuted", "unaided")
_ENDPOINTS = ("title", "access")
_ARITY = {"abs": 1, "ifpos": 3, "add": 2, "sub": 2, "mul": 2, "div": 2, "min": 2, "max": 2}
_LABELS = ("wrong_accept", "wrong_return", "missed_offer", "missed_return",
           "better_offer_instead", "better_return_instead", "blocked_return")


def _need(condition):
    if not condition:
        raise ValueError("Inconsistent upgrade evidence")


def _encoded(item):
    return json.dumps(item, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _program(data):
    """The independent interpreter assumes validated arithmetic expressions."""
    _need(type(data) is dict and set(data) == {"offer", "restore"})

    def size(node, names, depth=1):
        _need(depth <= 8)
        if type(node) is str:
            _need(node in names)
            return 1
        if type(node) in (int, float):
            _need(-8 <= node <= 8 and (Fraction(str(node))*1000000).denominator == 1)
            return 1
        _need(type(node) is list and node and type(node[0]) is str and
              _ARITY.get(node[0]) == len(node)-1)
        return 1 + sum(size(c, names, depth+1) for c in node[1:])

    names = set("xyrc")
    _need(size(data["offer"], names) <= 48)
    names.update(("q", "t", "b", "d", "n", "m", "bias", "rate", "miss", "wrong"))
    _need(size(data["restore"], names) <= 48)
    return _encoded(data)


def _groups(rows, length):
    _need(type(rows) is list and len(rows) == length)
    for row in rows:
        _need(type(row) is list and len(row) == 4 and
              all(type(x) is int and 0 <= x <= 3 for x in row))
    return [tuple(map(tuple, rows[j:j+12])) for j in range(0, length, 12)]


def _cost(key, group):
    program = json.loads(key)
    total = 0
    for mode in ("recent", "own"):
        records = independent(program, group[:6], group[6:], mode)
        _need(len(records) == 6)
        for record, row in zip(records, group[6:], strict=True):
            p = record["prediction"]
            loss = sum((p-120*int(i < row[3]))**2 for i in range(3))
            _need(loss == record["loss"])
            total += loss
    return total


def _rebuild(development, programs, cost):
    """Reconstruct the available alternatives without consulting held data."""
    _need(type(development) is list and len(development) == 4)
    panels = []
    for block in development:
        _need(type(block) is dict and set(block) == {"train", "approval"})
        _groups(block["train"], 36)
        panels.append(_groups(block["approval"], 24))

    _need(type(programs) is list and len(programs) == 9)
    traces, starts = {}, {}
    for path in programs:
        _need(type(path) is dict and set(path) == {"arm", "line", "start", "updates"})
        arm, line = path["arm"], path["line"]
        _need(arm in _ARMS and type(line) is int and line in range(3) and (arm, line) not in traces)
        first = _program(path["start"])
        _need(starts.setdefault(line, first) == first)
        stack, trace = [first], []
        _need(type(path["updates"]) is list and len(path["updates"]) == 4)
        for groups, item in zip(panels, path["updates"], strict=True):
            _need(type(item) is dict and set(item) == {"submitted", "choice", "totals", "depth", "active"})
            options = {"hold": stack[-1]}
            if len(stack) > 1:
                options["return"] = stack[-2]
            if item["submitted"] is not None:
                options["adopt"] = _program(item["submitted"])
            totals = {k: sum(cost(p, group) for group in groups) for k, p in options.items()}
            _need(_encoded(item["totals"]) == _encoded(totals))
            # Strict improvements in this order implement hold, return, adopt tie priority.
            chosen = "failed"
            if "adopt" in options:
                chosen = "hold"
                for key in ("return", "adopt"):
                    if key in totals and totals[key] < totals[chosen]:
                        chosen = key
            _need(chosen == item["choice"])
            if chosen == "adopt":
                stack.append(options["adopt"])
            elif chosen == "return":
                stack.pop()
            _need(type(item["depth"]) is int and len(stack) == item["depth"])
            _need(stack[-1] == _program(item["active"]))
            trace.append((chosen, options))
        traces[arm, line] = trace
    return traces


def _errors(choice, gains):
    """Overlapping labels. A failed slot cannot override its parent."""
    if choice == "failed":
        return ["blocked_return"] if gains.get("return", 0) > 0 else []
    if choice == "hold":
        return [label for key, label in (("adopt", "missed_offer"), ("return", "missed_return"))
                if gains.get(key, 0) > 0]
    labels = []
    if gains[choice] < 0:
        labels.append("wrong_accept" if choice == "adopt" else "wrong_return")
    if choice == "return" and gains["adopt"] > gains[choice]:
        labels.append("better_offer_instead")
    if choice == "adopt" and "return" in gains and gains["return"] > gains[choice]:
        labels.append("better_return_instead")
    return labels


def _endpoint(groups, traces, cost, answers):
    # Six targets and two modes per held group. Each loss has denominator 43200.
    def units(value, writers=1):
        return round(1000*value/(43200*12*len(groups)*writers), 9)

    def summary(values):
        present = [v for v in values if v is not None]
        return dict(writers=[units(v) if v is not None else None for v in values],
                    mean=units(sum(present), len(present)) if present else None,
                    missing=len(values)-len(present))

    @cache
    def held(key):
        return sum(cost(key, group) for group in groups)

    expected = []
    lines = {}
    for (arm, line), path in traces.items():
        actions = []
        for wave, (choice, options) in enumerate(path):
            parent = held(options["hold"])
            gains = {k: parent - held(p) for k, p in options.items()}
            gain = gains.get(choice, 0)
            regret = max(gains.values()) - gain
            actions.append(dict(choice=choice, gain=units(gain), regret=units(regret)))
            lines[arm, line, wave] = (choice, gains, gain, regret)
        expected.append(dict(arm=arm, line=line, actions=actions))
    _need(_encoded(expected) == _encoded(answers["approvals"]))

    output = {}
    for arm in _ARMS:
        waves = []
        for wave in range(4):
            submitted, actual, detail = [], [], []
            counts = Counter(dict.fromkeys(("hold", "return", "adopt", "failed",
                                            "correctable", *_LABELS), 0))
            for i in range(3):
                choice, gains, gain, regret = lines[arm, i, wave]
                submitted.append(gains.get("adopt"))
                actual.append(gain)
                errors = _errors(choice, gains)
                correctable = choice != "failed" and regret > 0
                counts[choice] += 1
                counts["correctable"] += int(correctable)
                counts.update(errors)
                detail.append(dict(line=i, choice=choice, gains={k: units(v) for k, v in gains.items()},
                                   regret=units(regret), errors=errors, correctable=correctable))
            waves.append(dict(submitted=summary(submitted), actual=summary(actual),
                              counts=dict(counts), lines=detail))
        output[arm] = waves
    return output


def check_stack(development, programs, held, answers):
    """Check every approval and hindsight record, then report endpoint/arm/wave."""
    try:
        cost = cache(_cost)
        traces = _rebuild(development, programs, cost)
        _need(type(held) is dict and set(held) == set(_ENDPOINTS))
        _need(type(answers) is dict and set(answers) == set(_ENDPOINTS))
        n = len(held["title"])
        _need(20 <= n <= 64)
        report = {}
        for name in _ENDPOINTS:
            _need(type(held[name]) is list and len(held[name]) == n)
            groups = [_groups(rows, 12)[0] for rows in held[name]]
            report[name] = _endpoint(groups, traces, cost, answers[name])
        return report
    except (KeyError, TypeError, IndexError, OverflowError, RecursionError) as exc:
        raise ValueError("Malformed upgrade evidence") from exc
