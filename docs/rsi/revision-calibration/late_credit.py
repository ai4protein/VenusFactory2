"""Descriptive follow-up of frozen whole-program choices, without rescoring.

Gg's next-wave review is in the G(g+1) event, including for the arm
whose author never saw it. A valid informed next slot is an opportunity
for feedback, not evidence of attention or of a causal effect.

Install and restore compare with keeping. Keep compares with the better
available switch on each panel. A keep of an identical proposal is shown
separately, even when forgoing restoration was costly. The proposal's
predicted metric always compares install with keep, regardless of choice.
Sparse count tables omit zero entries. Agreement counts require two
strict directions. An unresolved rounded difference is not a tie.
Missed install and restore counts can overlap. For a keep, a repeated
loss may involve different alternatives. Only count witnesses with a
strict advantage beyond the panel's display tolerance.
"""

from collections import Counter, defaultdict
from fractions import Fraction
from hashlib import sha256
import json
from math import isfinite


_ARMS = ("linked", "reassigned", "uninformed")
_METRICS = ("yield", "adoption", "refusal", "reversal", "regret")
_STATUS = ("valid", "invalid_expression", "failed_delivery")
_DISPLAY = Fraction(1, 100000)  # Two five-decimal scores, half a unit each.
_EPS = Fraction(1, 10**12)  # Consistency check for already exported floats.


def _need(ok):
    if not ok:
        raise ValueError("Inconsistent program follow-up")


def _number(x):
    _need(type(x) in (int, float) and isfinite(x) and -2 <= x <= 2)
    return Fraction(str(x))


def _hash(program):
    encoded = json.dumps(program, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return sha256(encoded.encode()).hexdigest()


def _lines(source):
    rows = source["lines"]
    _need(type(rows) is list and len(rows) == 9)
    table = {(r["line"], r["arm"]): r for r in rows if type(r["line"]) is int}
    _need(set(table) == {(i, arm) for i in range(3) for arm in _ARMS})
    return table


def _direction(x, tolerance):
    if abs(x) <= tolerance:
        return "uncertain"
    return "loss" if x < 0 else "gain"


def _margin(scores, move):
    if move != "keep":
        return scores[move] - scores["keep"]
    return scores["keep"] - max(v for k, v in scores.items() if k != "keep")


def _missed(scores, move, tolerance):
    return {k for k, x in scores.items() if move == "keep" and x - scores["keep"] > tolerance}


def _review(review, rule, options):
    _need(review["choice"] == rule["move"] and review["prediction"] == rule["prediction"])
    _need(review["options"].keys() == options.keys())
    values = {}
    for key, vector in review["options"].items():
        _need(type(vector) is list and len(vector) == len(_METRICS))
        values[key] = list(map(_number, vector))
        _need(all(x >= 0 and (x * 100000).denominator == 1 for x in values[key]))
    for key in options:
        for other in options:
            if options[key] == options[other]:
                _need(values[key] == values[other])
    scores = {k: v[0] for k, v in values.items()}
    metric = _METRICS.index(rule["prediction"])
    forecast = values["install"][metric] - values["keep"][metric]
    return (_direction(_margin(scores, rule["move"]), _DISPLAY),
            _direction(-forecast if metric else forecast, _DISPLAY),
            _missed(scores, rule["move"], _DISPLAY))


def _calibration(result, rule, options, distinct):
    move = rule["move"]
    _need(result["move"] == move and result["prediction"] == rule["prediction"])
    _need(result["distinct_proposal"] is distinct)
    _need(result["options"].keys() == options.keys())
    scores = {k: _number(v) for k, v in result["options"].items()}
    _need(min(scores.values()) >= 0)
    for key in options:
        for other in options:
            if options[key] == options[other]:
                _need(scores[key] == scores[other])
    change = _number(result["change"])
    regret = _number(result["lost_to_best"])
    _need(abs(change - scores[move] + scores["keep"]) <= _EPS)
    _need(regret >= 0 and abs(regret - max(scores.values()) + scores[move]) <= _EPS)
    # These differences were formed before conversion to float in assess.
    error = regret > 0 if move == "keep" else change < 0
    _need(result["mistaken"] is error)
    if move == "keep":
        # A non-error can still be tied with an alternative. Only the
        # rounded option scores are available for a positive advantage.
        direction = "loss" if error else _direction(_margin(scores, move), _EPS)
    else:
        direction = "tie" if change == 0 else _direction(change, 0)
    forecast = _number(result["predicted_gain"])
    _need(result["prediction_met"] is (forecast > 0))
    _need(distinct or forecast == 0)
    if rule["prediction"] == "yield":
        _need(abs(forecast - scores["install"] + scores["keep"]) <= _EPS)
    return (direction, "tie" if forecast == 0 else _direction(forecast, 0),
            _missed(scores, move, _EPS))


def _line(path, result, reviews):
    programs, decisions = path["programs"], path["decisions"]
    _need(len(programs) == 5 and len(decisions) == len(result["changes"]) == 4)
    _need(result["policies"] == list(map(_hash, programs)))
    _need(reviews[0] is None)
    stack = [programs[0]]
    for i, (event, change) in enumerate(zip(decisions, result["changes"], strict=True)):
        status, rule = event["status"], event["rule"]
        _need(status in _STATUS and (status == "valid") == (rule is not None))
        review = reviews[i + 1] if i < 3 else None
        if rule is None:
            _need(change == {"status": status} and review is None)
            _need(programs[i + 1] == stack[-1])
            yield (status, None, None, None, None)
            continue
        options = dict(keep=stack[-1], install=rule["program"])
        if len(stack) > 1:
            options["restore"] = stack[-2]
        move = rule["move"]
        distinct = options["install"] != stack[-1]
        _need(move in options and rule["prediction"] in _METRICS)
        _need(move != "install" or distinct)
        cal = _calibration(change, rule, options, distinct)
        if move == "install":
            stack.append(options["install"])
        elif move == "restore":
            stack.pop()
        _need(programs[i + 1] == stack[-1])
        if i == 3:
            dev, exposure = None, "no_later_wave"
        else:
            dev = _review(review, rule, options)
            following = decisions[i + 1]["status"]
            exposure = ("withheld" if path["arm"] == "uninformed" else
                        "informed_valid" if following == "valid" else "next_" + following)
        kind = "duplicate_keep" if move == "keep" and not distinct else move
        yield (status, kind, exposure, dev, cal)


def _counts(rows):
    status, exposure = Counter(), Counter()
    moves = defaultdict(Counter)
    for state, kind, seen, dev, cal in rows:
        status[state] += 1
        if kind is None:
            continue
        exposure[seen] += 1
        counts = moves[kind]
        counts["choices"] += 1
        for alternative in cal[2]:
            counts["cal_missed_" + alternative] += 1
        if dev is not None:
            for alternative in dev[2]:
                counts["dev_missed_" + alternative] += 1
                if alternative in cal[2]:
                    counts["twice_missed_" + alternative] += 1
        for j, metric in enumerate(("decision", "prediction")):
            counts[metric + "_cal_" + cal[j]] += 1
            if dev is None:
                continue
            counts[metric + "_dev_" + dev[j]] += 1
            if dev[j] in ("loss", "gain") and cal[j] in ("loss", "gain"):
                relation = "agree" if dev[j] == cal[j] else "oppose"
                counts[metric + "_" + relation] += 1
                counts[metric + "_loss_twice"] += dev[j] == cal[j] == "loss"
                if seen == "informed_valid" and dev[j] == cal[j] == "loss":
                    counts[metric + "_loss_twice_before_valid"] += 1
            else:
                counts[metric + "_unresolved"] += 1
            if seen == "informed_valid" and dev[j] == "loss":
                counts[metric + "_loss_before_valid"] += 1
    return dict(slots=len(rows), status=dict(status), exposure=dict(exposure),
                moves={k: {a: n for a, n in v.items() if n} for k, v in moves.items()})


def summarize(frozen, feedback, results):
    """Return per-arm G1-G3 totals and separate G1 through G4 counts.

    Each move's decision_loss is an error against the specified witness.
    Prediction direction describes the stated metric, not forecast accuracy.
    Validation matches line, arm, step, retained code, legal alternatives,
    choice and prediction. It does not re-evaluate underlying article scores.
    """
    try:
        paths, scored = _lines(frozen), _lines(results)
        _need(type(feedback) is list and len(feedback) == 36)
        events = {e["case"]: e["review"] for e in feedback}
        _need(len(events) == 36)
        output = {}
        for arm in _ARMS:
            rows = []
            for line in range(3):
                reviews = [events[f"revision-{line}-{arm}-{g}"] for g in range(1, 5)]
                rows.append(list(_line(paths[line, arm], scored[line, arm], reviews)))
            output[arm] = dict(
                early=_counts([r for path in rows for r in path[:3]]),
                steps={str(i + 1): _counts([path[i] for path in rows]) for i in range(4)},
            )
        return output
    except (TypeError, LookupError, AttributeError, OverflowError) as exc:
        raise ValueError("Malformed program follow-up") from exc
