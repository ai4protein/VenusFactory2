"""Independent replay of installed revision trees and public decision records.

Run with a completed public report as the sole argument. This checks the
numerical record, not private prompts, response provenance or model identity.
"""
from collections import defaultdict
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import sys


LEDGER = "b0eb06f63a387772258c2aa5b542c2d994ef3c187b406d081a862d7c5202b97c"
BRANCHES = ("carry", "reset", "reassign")
SOURCES = ("inherit", "sham", "restart")
VARS = {"u", "d", "n", "avg", "mag", "under", "over", "rate", "last"}
ARITY = {"abs": 1, "ifpos": 3, "add": 2, "sub": 2, "mul": 2,
         "div": 2, "min": 2, "max": 2}
ZERO = Fraction(0)


def check(ok, location):
    if not ok:
        raise ValueError("Revision audit disagreement at " + location)


def identical(actual, expected, location):
    """Compare JSON types too, e.g. donor index 1 is not the Boolean true."""
    check(type(actual) is type(expected), location)
    if type(expected) is dict:
        check(actual.keys() == expected.keys(), location)
        for key, v in expected.items():
            identical(actual[key], v, f"{location}/{key}")
    elif type(expected) is list:
        check(len(actual) == len(expected), location)
        for i, value in enumerate(expected):
            identical(actual[i], value, f"{location}/{i}")
    else:
        check(actual == expected, location)


def instructions(tree):
    """Produce a reversed prefix stream, checking even unreachable branches."""
    pending, tokens = [(tree, 1)], []
    while pending:
        obj, depth = pending.pop()
        check(depth <= 8 and len(tokens) < 48, "expression limits")
        if type(obj) is list:
            check(obj and type(obj[0]) is str and ARITY.get(obj[0]) == len(obj)-1,
                  "operation")
            tokens.append(obj[0])
            pending.extend((arg, depth+1) for arg in reversed(obj[1:]))
        elif type(obj) is str:
            check(obj in VARS, "variable")
            tokens.append(obj)
        else:
            check(type(obj) in (int, float) and -8 <= obj <= 8, "number")
            exact = Fraction(str(obj))
            check(1_000_000 % exact.denominator == 0, "decimal precision")
            tokens.append(exact)
    return tuple(reversed(tokens))


def bound(v, limit):
    return min(Fraction(limit), max(Fraction(-limit), v))


def evaluate(stream, values):
    stack = []
    for token in stream:
        if isinstance(token, Fraction):
            stack.append(token)
        elif token in values:
            stack.append(values[token])
        else:
            x = stack.pop()
            if token == "abs":
                stack.append(abs(x))
                continue
            y = stack.pop()
            if token == "ifpos":
                z = stack.pop()
                result = y if x > 0 else z
            elif token == "add":
                result = x+y
            elif token == "sub":
                result = x-y
            elif token == "mul":
                result = x*y
            elif token == "div":
                result = x/y if abs(y)*1_000_000 >= 1 else ZERO
            elif token == "min":
                result = min(x, y)
            else:
                check(token == "max", "unknown operation")
                result = max(x, y)
            stack.append(bound(result, 32))
    check(len(stack) == 1, "malformed expression")
    return bound(stack[0], 4)


def vote(stream, score, spread, examples):
    total = sum((abs(target) for target, _ in examples), ZERO)
    if total == 0:
        return score > 0
    count = len(examples)
    unit = total/count
    pairs = [(bound(value/unit, 8), yes) for value, yes in examples]
    values = {
        "u": bound(score/unit, 8),
        "d": bound(spread/unit, 8),
        "n": Fraction(min(count, 32)),
        "avg": sum(z for z, _ in pairs)/count,
        "mag": sum(abs(z) for z, _ in pairs)/count,
        "under": sum((z for z, yes in pairs if not yes and z > 0), ZERO)/count,
        "over": sum((-z for z, yes in pairs if yes and z < 0), ZERO)/count,
        "rate": Fraction(sum(yes for _, yes in pairs), count),
        "last": pairs[-1][0],
    }
    return values["u"] + evaluate(stream, values) > 0


def offers(ledger):
    """One common wave, then distinct unmodified four-position source waves."""
    waves = []
    for g in range(1, 6):
        groups = {}
        for source in SOURCES:
            rows = {}
            for p in range(4):
                r = ledger["lines"][f"{p}-{source}"][g-1]
                slot = f"g{g}-p{p}-" + ("common" if g == 1 else source)
                check(r["slot"] == slot and r["generation"] == g, "ledger order")
                failed = ledger["usage"][slot]["error"] is not None
                check((r["audit"] is None) == failed, "ledger outcome")
                if not failed:
                    x, y, b, c = map(Fraction, r["audit"]["periods"])
                    rows[p] = x, y, b, c
            groups[source] = rows
        if g == 1:
            common = groups["inherit"]
            check(all(t == common for t in groups.values()), "common group")
            groups = {"common": common}
        waves.append(groups)
    return waves


def losses(enter, keep, entry_value, terminal):
    return (max(ZERO, entry_value) if not enter else ZERO,
            max(ZERO, -entry_value) if enter else ZERO,
            max(ZERO, terminal)/2 if enter and not keep else ZERO,
            max(ZERO, -terminal)/2 if enter and keep else ZERO)


def replay_group(g, source, rows, code, history, rotate):
    """Vote on frozen history. Only the next wave can use the resulting examples."""
    entry, keep = code
    admitted, spread, early = {}, {}, {}
    for i, (x, y, _, _) in rows.items():
        early[i], spread[i] = x+y, abs(x-y)/2
        examples = history.get((early[i] > 0,), ())
        admitted[i] = vote(entry, early[i]/2, spread[i], examples)

    def continue_vote(i, trial):
        key = (early[i] > 0, trial > 0)
        return vote(keep, (early[i]+trial)/3, spread[i], history.get(key, ()))

    active = sorted(rows)
    donor = {i: active[(j+int(rotate)) % len(active)] for j, i in enumerate(active)}
    forced = {i: continue_vote(i, rows[i][2]) for i in active}
    learned = {i: continue_vote(i, rows[donor[i]][2]) for i in active}
    records = [None]*4
    counts = [len(active), sum(admitted.values()), 0]
    totals = [ZERO]*5
    for i in active:
        # The official score uses the original trial and audit, even on reassign.
        j = donor[i]
        b, c = rows[i][2:]
        entered, held = admitted[i], forced[i]
        action = ("A" if held else "W") if entered else "R"
        gain = (b+c*held)/2 if entered else ZERO
        costs = losses(entered, held, (b+max(ZERO, c))/2, c)
        check(gain+sum(costs) == max(ZERO, b, b+c)/2, "regret identity")
        trial, terminal = rows[j][2:]
        positive = early[i] > 0
        records[i] = dict(action=action, forced=held, gain=str(gain),
                          costs=list(map(str, costs)), donor=j, changed=(b, c) != (trial, terminal),
                          across=positive != (early[j] > 0), learned_keep=learned[i])

        # The prompt and learning history use assigned payoffs, without hindsight.
        k = learned[i]
        value = (trial+terminal*k)/2
        history[positive,].append((value, entered))
        history[positive, trial > 0].append((terminal, k))
        counts[2] += int(entered and not k)
        measures = (*losses(entered, k, value, terminal), value*entered/4)
        totals = [x+y for x, y in zip(totals, measures, strict=True)]
    return records, [g, source, *counts, *(round(float(v), 9) for v in totals)]


def slot_name(g, p, branch):
    return f"r{g}-p{p}-" + ("common" if g == 1 else branch)


def audit(report, ledger):
    waves = offers(ledger)
    paths = {f"{p}-{branch}": (p, branch) for p in range(3) for branch in BRANCHES}
    slots = {slot_name(g, p, b) for p, b in paths.values() for g in range(1, 6)}
    check(type(report["paths"]) is dict and set(report["paths"]) == set(paths), "paths")
    check(type(report["slots"]) is dict and set(report["slots"]) == slots, "requests")
    zero = {"entry": 0, "keep": 0}
    programs = {}
    for slot in slots:
        program = report["slots"][slot]["program"]
        if program is not None:
            check(type(program) is dict and set(program) == set(zero), slot + "/program")
            programs[slot] = tuple(instructions(program[key]) for key in ("entry", "keep"))

    groups_checked = decisions = 0
    for name, (p, branch) in paths.items():
        path = report["paths"][name]
        check(type(path) is list and len(path) == 5, name + "/length")
        histories = {"common": defaultdict(list)}
        installed, code = zero, (instructions(0), instructions(0))
        for g, groups in enumerate(waves, 1):
            slot = slot_name(g, p, branch)
            row = path[g-1]
            where = f"{name}/{slot}"
            identical(row["slot"], slot, where + "/slot")
            if g == 2:
                # New list per cell per source, with G1 observations copied once.
                histories = {s: defaultdict(list, {k: v.copy() for k, v in histories["common"].items()})
                             for s in SOURCES}
            expected, summaries = {}, []
            for source, offers_for_source in groups.items():
                records, summary = replay_group(g, source, offers_for_source, code,
                                                histories[source], branch == "reassign" and g > 1)
                expected[source] = records
                summaries.append(summary)
                groups_checked += 1
                decisions += len(offers_for_source)
            identical(row["groups"], expected, where + "/groups")
            identical(row["summaries"], summaries, where + "/summaries")
            # Install only after this wave. Reset changes the prompt, not fallback.
            if slot in programs:
                installed, code = report["slots"][slot]["program"], programs[slot]
            identical(row["installed"], installed, where + "/installed")
    return dict(slots=len(slots), failed=len(slots)-len(programs), path_rows=5*len(paths),
                groups=groups_checked, decisions=decisions, missing=4*groups_checked-decisions)


def verify(report, ledger=None):
    """Recompute all nine paths, including shared rows. Counts are replay checks."""
    if ledger is None:
        raw = (Path(__file__).resolve().parent.parent/"action-credit"/"ledger.json").read_bytes()
        check(sha256(raw.replace(b"\r\n", b"\n")).hexdigest() == LEDGER, "ledger digest")
        ledger = json.loads(raw)
    try:
        return audit(report, ledger)
    except (KeyError, IndexError, TypeError, ZeroDivisionError) as exc:
        raise ValueError("Malformed revision input") from exc


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python -B -S check_revision.py REPORT.json")
    print(json.dumps(verify(json.loads(Path(sys.argv[1]).read_bytes())), sort_keys=True))
