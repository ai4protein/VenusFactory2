"""Exact multiset audit of supervisor histories, using only the public ledger."""

from collections import Counter
from fractions import Fraction
from itertools import permutations
import json
from math import factorial
from pathlib import Path
import sys

if __package__:
    from . import check
else:
    import check


def assignments(wave, mode):
    """Return recipient -> donor maps, retaining multiplicity for equal outcomes."""
    paths = sorted(wave)
    signal = {p: x + y > 0 for p, (x, y, _, _) in wave.items()}
    if mode == "joint":
        return [dict(zip(paths, paths))]
    if mode == "rotated":
        order = paths + paths
        return [{p: next(q for q in order[i+1:] if signal[q] == signal[p])
                 for i, p in enumerate(paths)}]
    maps = [dict(zip(paths, donors)) for donors in permutations(paths)
            if all(signal[p] == signal[q] for p, q in zip(paths, donors))]
    n = sum(signal.values())
    check.require(len(maps) == factorial(n) * factorial(len(paths) - n), "Permutation size")
    return maps


def predict(wave, state):
    entry, keep = state[:2], state[2:]
    actions, forced = ["-"] * 4, ["-"] * 4
    for path, (x, y, b, _) in wave.items():
        e = int(x + y > 0)
        trial = x + y + entry[e] > 0
        retain = x + y + b + keep[2*e + (b > 0)] > 0
        actions[path] = ("A" if retain else "W") if trial else "R"
        forced[path] = "1" if retain else "0"
    return "".join(actions), "".join(forced)


def feedback(wave, forced, donors):
    # Multiply the entry numerator by 2 and continuation numerator by 3.
    # Positive shrinkage denominators do not affect the threshold decisions.
    buckets = [[] for _ in range(6)]
    for path, (x, y, b, _) in wave.items():
        e = int(x + y > 0)
        c = wave[donors[path]][3]
        buckets[e].append(b + c if forced[path] == "1" else b)
        buckets[2 + 2*e + (b > 0)].append(3*c)
    return tuple(sum(a)/len(a) if a else Fraction(0) for a in buckets)


def earned(waves, actions):
    total = Fraction(0)
    for g, wave in enumerate(waves[1:], 1):
        for p, (_, _, b, c) in wave.items():
            action = actions[4*g + p]
            if action != "R":
                total += b + c if action == "A" else b
    return total / 32  # Two periods per slot and 16 scheduled slots, including failures.


def traces(waves, mode="all"):
    """Merge histories only when both trace prefixes and all six credits agree."""
    states = Counter({("", "", (Fraction(0),) * 6): 1})
    size = 1
    for wave in waves[:4]:
        maps = assignments(wave, mode)
        size *= len(maps)
        next_states, cache = Counter(), {}
        for (a, f, state), count in states.items():
            actions, forced = predict(wave, state)
            if forced not in cache:
                cache[forced] = Counter(feedback(wave, forced, donor) for donor in maps)
            for delta, weight in cache[forced].items():
                updated = tuple(x + y for x, y in zip(state, delta))
                next_states[a + actions, f + forced, updated] += count * weight
        states = next_states
    result = Counter()
    for (a, f, state), count in states.items():
        actions, forced = predict(waves[4], state)
        result[a + actions, f + forced, earned(waves, a + actions)] += count
    check.require(sum(result.values()) == size, "Lost assignments")
    return result


def reference(waves, policy):
    rows, _ = check.replay(waves, policy)
    action = "".join(row["action"] or "-" for row in rows)
    forced = "".join({None: "-", True: "1", False: "0"}[row["forced"]] for row in rows)
    value = sum(Fraction(row["value"]) for row in rows[4:]) / 16
    return action, forced, value


def verify(report):
    """Compare complete trace multiplicities and verify identity and forward rotation."""
    ledger = json.loads(check.LEDGER.read_bytes())
    summary = {}
    for arm in check.ARMS:
        waves, _ = check.history(ledger, arm)
        expected = traces(waves)
        for mode in ("joint", "rotated"):
            key = reference(waves, mode)
            check.require(traces(waves, mode) == Counter({key: 1}) and key in expected,
                          f"{arm}: {mode} trace mismatch")
        reported = Counter()
        for row in report["arms"][arm]["traces"]:
            n = row["count"]
            check.require(type(n) is int and n > 0, f"{arm}: invalid multiplicity")
            reported[row["actions"], row["forced"], check.rational(row["mean"])] += n
        if reported != expected:
            raise ValueError(f"{arm}: missing {expected - reported}, extra {reported - expected}")
        summary[arm] = dict(assignments=sum(expected.values()), joint_traces=len(expected),
                            action_traces=len({key[0] for key in expected}))
    return summary


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python -B check_permutations.py REPORT.json")
    print(json.dumps(verify(json.loads(Path(sys.argv[1]).read_bytes())), sort_keys=True))
