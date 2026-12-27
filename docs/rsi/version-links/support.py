"""Single-offer bounds for the correction language on fixed historical evidence.

Never feed a changed action back. Counts and absolute changes can choose a
different tree or order per offer, so their sums are upper bounds, not gains
attainable by a single learned policy or a single ordering of prior waves.
"""

from fractions import Fraction as Q
from hashlib import sha256
from itertools import permutations, product
import json
from pathlib import Path

from correction import decide


LEDGER = Path(__file__).resolve().parent.parent / "action-credit" / "ledger.json"
EXPECTED = "b0eb06f63a387772258c2aa5b542c2d994ef3c187b406d081a862d7c5202b97c"
SOURCES = ("inherit", "sham", "restart")
CLASSES = ("empty", "all_zero", "above", "below_or_equal", "variable")


def _action(enter, keep):
    return ("A" if keep else "W") if enter else "R"


def _value(enter, keep, b, c):
    return (b + keep*c)/2 if enter else Q()


def _fixed(x, y, b, c):
    return x + y > 0, x + y + b > 0


def load():
    raw = LEDGER.read_bytes().replace(b"\r\n", b"\n")
    if sha256(raw).hexdigest() != EXPECTED:
        raise ValueError("Historical ledger changed")
    lines = json.loads(raw)["lines"]
    sources = {}
    for source in SOURCES:
        waves = []
        for g in range(1, 6):
            wave = []
            for p in range(4):
                item = lines[f"{p}-{source}"][g-1]
                if g == 1 and item != lines[f"{p}-inherit"][0]:
                    raise ValueError("Inconsistent shared first wave")
                if item["audit"] is None:
                    if item["vote"] is not None or item["submitted"] is not None:
                        raise ValueError("Decision on missing offer")
                    wave.append(None)
                    continue
                offer = tuple(map(Q, item["audit"]["periods"]))
                fixed = _fixed(*offer)
                if (_action(*fixed) != item["vote"] or
                        _value(*fixed, *offer[2:]) != Q(item["audit"]["realized"])):
                    raise ValueError("Inconsistent fixed decision")
                wave.append(offer)
            waves.append(tuple(wave))
        sources[source] = tuple(waves)
    return sources


def _stage(u, history, effect):
    # History items are (generation, path, target, contemporaneous choice).
    mass = sum((abs(r[2]) for r in history), Q())
    scale = mass / len(history) if history else None
    if not history:
        status = "empty"
    elif not mass:
        status = "all_zero"
    elif u > 4*scale:
        status = "above"
    elif u <= -4*scale:
        status = "below_or_equal"
    else:
        # Constants -4 and +4 attain both actions, including a tie at u=+4s.
        status = "variable"
    return dict(status=status, matched=len(history), scale=str(scale) if history else None,
                variable_nonzero=status == "variable" and bool(effect))


def _last_choices(tree, u, d, history):
    """The final matching observation is the only order-sensitive input."""
    pairs = tuple(r[2:] for r in history)
    if not pairs:
        return None, {None: decide(tree, u, d, pairs)}
    generation = history[-1][0]
    answers = {}
    for j, (g, path, _, _) in enumerate(history):
        if g == generation:
            reordered = pairs[:j] + pairs[j+1:] + (pairs[j],)
            answers[path] = decide(tree, u, d, reordered)
    return generation, answers


def _order(rule, u, v, d, entry, keep):
    ge, e = _last_choices(rule["entry"], u, d, entry)
    gk, k = _last_choices(rule["keep"], v, d, keep)
    if ge is not None and ge == gk:
        # Continuation matches a subset of entry paths. Both last positions
        # must arise from the very same permutation of these paths.
        alternatives = {(e[order[-1]], k[next(p for p in reversed(order) if p in k)])
                        for order in permutations(e)}
    else:
        alternatives = set(product(e.values(), k.values()))
    baseline = e[next(reversed(e))], k[next(reversed(k))]
    return baseline, alternatives


def _changes(baseline, alternatives, b, c):
    original = _value(*baseline, b, c)
    maximum = max(abs(_value(*pair, b, c)-original) for pair in alternatives)
    return dict(entry=any(a != baseline[0] for a, _ in alternatives),
                forced=any(k != baseline[1] for _, k in alternatives),
                action=any(_action(*pair) != _action(*baseline) for pair in alternatives),
                payoff=bool(maximum), max_abs=str(maximum))


def _offer(offer, past, rule):
    x, y, b, c = offer
    early, forced = _fixed(*offer)
    u, v, d = (x+y)/2, (x+y+b)/3, abs(x-y)/2
    entry = [r[:4] for r in past if r[3] == early]
    keep = [(g, p, old_c, k) for g, p, _, e, trial, old_c, k in past
            if e == early and (trial > 0) == (b > 0)]
    a = _stage(u, entry, _value(True, forced, b, c))
    k = _stage(v, keep, c/2)
    trials = (False, True) if a["status"] == "variable" else (early,)
    retentions = (False, True) if k["status"] == "variable" else (forced,)
    result = dict(entry=a, keep=k, fixed_entry_keep_nonzero=early and k["variable_nonzero"],
                  possible=_changes((early, forced), set(product(trials, retentions)), b, c))
    if rule is not None:
        result["order"] = _changes(*_order(rule, u, v, d, entry, keep), b, c)
    return result


def _summary(rows, with_rule):
    observed = [r for r in rows if not r["missing"]]
    result = dict(scheduled=len(rows), delivered=len(observed), missing=len(rows)-len(observed))
    for stage in ("entry", "keep"):
        counts = {s: sum(r[stage]["status"] == s for r in observed) for s in CLASSES}
        counts["variable_nonzero"] = sum(r[stage]["variable_nonzero"] for r in observed)
        result[stage] = counts
    result["fixed_entry_keep_nonzero"] = sum(r["fixed_entry_keep_nonzero"] for r in observed)
    for kind in (("possible", "order") if with_rule else ("possible",)):
        totals = {s: sum(r[kind][s] for r in observed) for s in ("entry", "forced", "action", "payoff")}
        totals["mean_max_abs"] = str(sum((Q(r[kind]["max_abs"]) for r in observed), Q())/len(rows))
        result[kind] = totals
    return result


def audit(waves, rule=None):
    """Audit one five-wave source, including missing positions in every denominator."""
    if len(waves) != 5 or any(len(wave) != 4 for wave in waves):
        raise ValueError("Expected five waves of four positions")
    rows, past, groups = [], [], {}
    for g, wave in enumerate(waves, 1):
        completed = []
        for p, offer in enumerate(wave):
            row = dict(g=g, path=p, missing=offer is None)
            if offer is not None:
                if len(offer) != 4 or not all(type(v) is Q for v in offer):
                    raise ValueError("Expected four fractions")
                if g > 1:
                    row.update(_offer(offer, past, rule))
                early, forced = _fixed(*offer)
                b, c = offer[2:]
                completed.append((g, p, _value(True, forced, b, c), early, b, c, forced))
            if g > 1:
                rows.append(row)
        past.extend(completed)
        if g > 1:
            groups[str(g)] = _summary(rows[-4:], rule is not None)
    return dict(all=_summary(rows, rule is not None), by_generation=groups, rows=rows)


def analyze(rule=None):
    return {source: audit(waves, rule) for source, waves in load().items()}


if __name__ == "__main__":
    print(json.dumps({k: v["all"] for k, v in analyze().items()}, sort_keys=True, indent=2))
