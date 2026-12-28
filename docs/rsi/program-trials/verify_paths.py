"""Independent path audit from the supplied triplet expectations.

No program evaluator or study modules are imported. Callers must separately
verify the numbers for each (block, step, program) against the source pools.
"""

from fractions import Fraction
from hashlib import sha256
from itertools import product
import json


_FIELDS = ("b", "l", "g", "kind", "arm", "prior", "shift")
_PARTS = ("sample", "edit", "gate")
_FREE = ("neither", "generate", "approve", "both")
_LIVE = (*_FREE, "disabled", "hold", "accept", "rollback")
_FIXED = ("hold", "accept", "rollback")
_SCALE = 10**6


def _require(ok, note):
    if not ok:
        raise ValueError("Program path mismatch: " + note)


def _digest(code):
    raw = json.dumps(code, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return sha256(raw.encode()).hexdigest()


def _fits(tree):
    count = 0
    todo = [(tree, 1)]
    while todo:
        node, depth = todo.pop()
        count += 1
        if count > 48 or depth > 8:
            return False
        if isinstance(node, list):
            _require(len(node) >= 2 and type(node[0]) is str, "empty expression")
            todo.extend((child, depth + 1) for child in node[1:])
        elif type(node) in (int, float):
            _require((_SCALE * Fraction(str(node))).denominator == 1, "literal precision")
        else:
            _require(type(node) is str, "literal")
    return True


def _fraction(value):
    _require(type(value) is str, "expected rational string")
    return Fraction(value)


def _triplet(raw):
    _require(type(raw) is list and len(raw) == 4, "triplet shape")
    result = tuple(map(_fraction, raw))
    _require(all(0 <= x <= limit for x, limit in zip(result, (2, 2, 2, 1))), "triplet range")
    return result


def _advance(stack, offer, action):
    if action == 1:
        return stack + [offer]
    return stack[:-1] if action == 2 else stack[:]


def _correction(code, error):
    if not error:
        return 0
    gap, loser, witness, changed, _ = error
    score = sum(int(code[k] == witness[k]) - int(code[k] == loser[k]) for k in changed)
    return gap * score / (2 * len(changed))


def _rewrite(donor, error):
    if not error:
        return _digest(donor), 0
    gap, _, witness, changed, terminal = error
    q = round(_SCALE * gap / (1 + gap))
    out = donor.copy()
    fallbacks = 0
    for k in (("edit", "gate") if terminal else ("sample",)):
        if not q or k not in changed or donor[k] == witness[k]:
            continue
        mixed = ["add", ["mul", (_SCALE-q) / _SCALE, donor[k]],
                 ["mul", q / _SCALE, witness[k]]]
        if not _fits(mixed):
            mixed = witness[k]
            fallbacks += 1
        out[k] = mixed
    return _digest(out), fallbacks


def _audit(bank, evidence, action):
    """Evaluate any assigned action, even if the spine itself accepted."""
    menu, results = evidence
    utilities = {i: sum(x[:3]) for i, x in results.items()}
    choices = [i for i in (1, 2) if i in results]
    other = 0 if action or not choices else max(choices, key=utilities.get)
    regret = max(utilities.values()) - utilities[action]
    gap = max(0, utilities[other] - utilities[action])
    if not gap:
        return gap, regret, None
    loser, witness = bank[menu[action]], bank[menu[other]]
    changed = tuple(k for k in _PARTS if loser[k] != witness[k])
    _require(changed, "different returns for structurally equal versions")
    terminal = results[other][2] - results[action][2]
    # The support difference equals gap minus the terminal difference.
    return gap, regret, (gap, loser, witness, changed, 2*terminal > gap)


def _transition(bank, data, seen, key, stack, donor, error):
    b, _, g, kind, arm, _, _ = key
    record = data.pop(key)
    _require(record["stack"] == stack, "parent stack")
    repaired = arm in ("both", "generate", "disabled")
    corrected = arm in ("both", "approve", "disabled")
    candidate, fallback = _rewrite(bank[donor], error if repaired else None)
    _require(candidate in bank and candidate == record["candidate"], "candidate")
    _require(type(record["fallback"]) is int and fallback == record["fallback"], "graft count")
    menu = [stack[-1], None if candidate in stack else candidate,
            stack[-2] if len(stack) > 1 else None]
    _require(record["options"] == menu, "options")
    for name in ("pilot", "vote", "audit"):
        rows = record[name]
        _require(type(rows) is list and len(rows) == 3 and
                 all((row is None) == (v is None) for row, v in zip(rows, menu)),
                 name + " availability")
    pilots = {i: _triplet(record["pilot"][i]) for i in range(3) if menu[i] is not None}
    scores = {}
    for i, row in pilots.items():
        value = sum(row[:3])
        if corrected:
            value += _correction(bank[menu[i]], error)
        _require(value == _fraction(record["vote"][i]), "pilot vote")
        scores[i] = value
    if kind == "spine":
        selected = 1
    elif arm in _FIXED:
        requested = _FIXED.index(arm)
        selected = requested if requested in scores else 0
    else:
        feasible = [i for i in scores if arm != "disabled" or i != 2]
        selected = min(feasible, key=lambda i: (-scores[i], i))
    _require(selected in scores and type(record["choice"]) is int and
             record["choice"] == selected, "decision")
    after = _advance(stack, candidate, selected)
    _require(record["after"] == after, "successor stack")

    # Open the audit only after committing to the action. The same experimental
    # cell is shared across lines, forks and assigned histories.
    outcomes = {}
    for i, pilot in pilots.items():
        outcomes[i] = _triplet(record["audit"][i])
        state = (b, g, menu[i])
        pair = (pilot, outcomes[i])
        _require(seen.setdefault(state, pair) == pair, "conflicting cell expectations")
    evidence = menu, outcomes
    gap, regret, next_error = _audit(bank, evidence, selected)
    _require(_fraction(record["gap"]) == gap, "gap")
    _require(_fraction(record["regret"]) == regret, "regret")
    return after, next_error, evidence


def validate(bank, donors, records):
    """Check all 5,109 scheduled records and return True, or raise ValueError."""
    try:
        _require(type(bank) is dict and type(donors) is list and len(donors) == 3, "inputs")
        for identity, program in bank.items():
            _require(type(program) is dict and set(program) == set(_PARTS) and
                     identity == _digest(program) and all(map(_fits, program.values())),
                     "program hash or dimensions")
        for line in donors:
            _require(type(line) is list and len(line) == 5 and all(v in bank for v in line)
                     and line[0] == donors[0][0], "donor schedule")
        _require(type(records) is list and len(records) == 5109, "schedule size")
        data = {}
        for row in records:
            key = tuple(row[field] for field in _FIELDS)
            _require(all(type(x) is int for x in key[:3]+key[5:]) and
                     all(type(x) is str for x in key[3:5]) and key not in data, "schedule key")
            data[key] = row

        seen = {}

        def consume(key, before, previous=None):
            try:
                return _transition(bank, data, seen, key, before, donors[key[1]][key[2]], previous)
            except (ValueError, LookupError, TypeError, ArithmeticError) as exc:
                raise ValueError(f"Invalid record {key}: {exc}") from exc

        # Build all assigned prefixes before crossing blocks. A rotated
        # history supplies a witness, never a new state or pilot.
        prefix = {}
        for b, line in product(range(13), range(3)):
            stack = donors[line][:1]
            for g in (1, 2, 3):
                start = stack
                stack, _, evidence = consume((b, line, g, "spine", "assigned", -1, 0), start)
                if g >= 2:
                    for prior in range(3):
                        before = _advance(start, donors[line][g], prior)
                        event = _audit(bank, evidence, prior)[2]
                        prefix[b, line, g+1, prior] = before, event
        for (b, line, g, prior), (before, local) in prefix.items():
            for arm in _FREE:
                for shift in range(13 if arm == "both" else 1):
                    error = prefix[(b+shift) % 13, line, g, prior][1] if shift else local
                    consume((b, line, g, "fork", arm, prior, shift), before, error)

        for b, line, arm in product(range(13), range(3), _LIVE):
            stack, previous = donors[line][:1], None
            for g in range(1, 5):
                stack, previous, _ = consume((b, line, g, "live", arm, -1, 0), stack, previous)
        _require(not data, "unconsumed records")
        # Two full triplets per distinct block-step, shared by every program.
        sources = {(b, g) for b, g, _ in seen}
        _require(len(sources)*2*3*8 == 2496, "full-label budget")
        return True
    except (LookupError, TypeError, ArithmeticError) as exc:
        raise ValueError("Malformed program audit input") from exc
