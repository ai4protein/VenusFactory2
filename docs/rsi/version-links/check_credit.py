"""Independent integer replay of four feedback perturbations on public offers.

No learner or primary evaluator is imported. Run without arguments to compute
reference summaries, or with a JSON report to compare every trace and weight.
"""
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import permutations
import json
from math import factorial, lcm, prod
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parent.parent
LEDGER = "b0eb06f63a387772258c2aa5b542c2d994ef3c187b406d081a862d7c5202b97c"
SOURCES = ("inherit", "sham", "restart")
MODES = ("pair", "entry", "terminal", "direct")
EMPTY = (0,) * 6


def require(ok, name):
    if not ok:
        raise ValueError("Credit audit disagreement at " + name)


def read_offers(ledger, source):
    """Remove absent slots from donor pools but retain their original positions."""
    waves = []
    for g in range(1, 6):
        delivered = {}
        for i in range(4):
            r = ledger["lines"][f"{i}-{source}"][g-1]
            slot = f"g{g}-p{i}-" + ("common" if g == 1 else source)
            require(r["slot"] == slot and r["generation"] == g, "offer order")
            if ledger["usage"][slot]["error"] is not None:
                require(r["audit"] is None and r["submitted"] is None, "failed slot")
                continue
            x, y, b, c = map(Fraction, r["audit"]["periods"])
            delivered[i] = (x+y, b, c)
        waves.append(delivered)
    # Divide a group sum by at most 4. Multiplying all period values by
    # lcm(1,2,3,4) as well as their own common denominator keeps means exact.
    scale = 12 * lcm(*(v.denominator for group in waves for row in group.values() for v in row))
    return [{p: tuple(int(v*scale) for v in row) for p, row in group.items()} for group in waves], scale


def keep_cell(early, trial):
    return 2 + 2*(early > 0) + (trial > 0)


def choices(state, wave):
    """The first two sums multiply entry evidence by 2, the last four by 3."""
    acts, forced = ["-"]*4, ["-"]*4
    for i, (early, b, _) in wave.items():
        enter = early + state[int(early > 0)] > 0
        keep = early + b + state[keep_cell(early, b)] > 0
        acts[i] = ("A" if keep else "W") if enter else "R"
        forced[i] = "1" if keep else "0"
    return "".join(acts), "".join(forced)


def feedback(wave, donors, mode, sealed):
    """Accumulate the two kinds of evidence separately after the current votes."""
    totals, sizes = [0]*6, [0]*6
    for i, j in zip(wave, donors, strict=True):
        x, b, c = wave[i]
        _, donor_b, donor_c = wave[j]
        if mode == "pair":
            b, c = donor_b, donor_c
            value = b + c*sealed[i, j]
        elif mode == "entry":
            value = donor_b + donor_c*sealed[j]
        elif mode in ("terminal", "direct", "linked"):
            value = b + c*sealed[i]
            if mode != "linked":
                c = donor_c
        else:
            raise ValueError("Unknown intervention")
        for index, observation in ((int(x > 0), value), (keep_cell(x, b), 3*c)):
            totals[index] += observation
            sizes[index] += 1
    delta = []
    for total, n in zip(totals, sizes, strict=True):
        require(n == 0 or total % n == 0, "exact generation mean")
        delta.append(total // n if n else 0)
    return tuple(delta)


def add(state, delta):
    return tuple(a+b for a, b in zip(state, delta, strict=True))


def linked(waves):
    """Recover the control, including hypothetical keeps on refused proposals."""
    state, actions, forced, controls = EMPTY, "", "", []
    for wave in waves:
        a, k = choices(state, wave)
        sealed = {i: int(k[i]) for i in wave}
        controls.append(sealed)
        state = add(state, feedback(wave, wave, "linked", sealed))
        actions += a
        forced += k
    return actions, forced, controls


def payoff(waves, scale, actions):
    total = 0
    for g in range(1, 5):
        for i, (_, b, c) in waves[g].items():
            a = actions[4*g+i]
            total += {"R": 0, "W": b, "A": b+c}[a]
    return Fraction(total, 2*16*scale)


def distribution(waves, scale, mode, controls):
    """Merge only histories with identical sufficient statistics and vote prefixes."""
    require(mode in MODES, "mode")
    frontier = Counter({(EMPTY, "", ""): 1})
    for g, wave in enumerate(waves[:4]):
        changes, next_wave = {}, Counter()
        for (state, actions, forced), count in frontier.items():
            a, k = choices(state, wave)
            if mode == "pair":
                # Re-evaluate each hypothetical B for its recipient, using
                # only the state that preceded this generation.
                sealed = {(i, j): int(x + b + state[keep_cell(x, b)] > 0)
                          for i, (x, _, _) in wave.items() for j, (_, b, _) in wave.items()}
            elif mode == "direct":
                sealed = controls[g]
            else:
                sealed = {i: int(k[i]) for i in wave}
            # All donor assignments have the same credits for any two states
            # with the same sealed prediction table in this particular wave.
            key = tuple(sealed.items())
            if key not in changes:
                changes[key] = Counter(feedback(wave, donors, mode, sealed)
                                       for donors in permutations(wave))
            for delta, ways in changes[key].items():
                next_wave[add(state, delta), actions+a, forced+k] += count*ways
        frontier = next_wave

    totals = Counter()
    for (state, actions, forced), count in frontier.items():
        a, k = choices(state, waves[4])
        totals[actions+a, forced+k] += count
    require(sum(totals.values()) == prod(factorial(len(w)) for w in waves[:4]),
            "permutation multiplicities")
    return [dict(actions=a, forced=k, count=totals[a, k], mean=str(payoff(waves, scale, a)))
            for a, k in sorted(totals)]


def verify(report):
    """Check the linked trace plus each reported multiset, including repeated payoffs."""
    raw = (ROOT/"action-credit"/"ledger.json").read_bytes()
    require(sha256(raw.replace(b"\r\n", b"\n")).hexdigest() == LEDGER, "ledger")
    ledger = json.loads(raw)
    reference = json.loads((ROOT/"supervisor"/"results.json").read_bytes())
    require(reference["ledger"] == LEDGER, "linked ledger")
    if report is not None:
        require(set(report["arms"]) == set(SOURCES), "source roster")
    summary = {}
    for source in SOURCES:
        waves, scale = read_offers(ledger, source)
        actual, forced, sealed = linked(waves)
        baseline = payoff(waves, scale, actual)
        prior = reference["arms"][source]["joint"]
        require(prior["later"]["mean"] == str(baseline) and len(prior["rows"]) == 20,
                source + " control mean")
        for i, row in enumerate(prior["rows"]):
            require((row["g"], row["path"]) == (i//4+1, i%4)
                    and (row["action"] or "-") == actual[i]
                    and {None: "-", True: "1", False: "0"}[row["forced"]] == forced[i],
                    source + " control actions")
        summary[source] = {}
        for mode in MODES:
            expected = distribution(waves, scale, mode, sealed)
            label = source + "/" + mode
            require(any((r["actions"], r["forced"]) == (actual, forced) for r in expected),
                    label + " identity")
            if mode == "entry":
                require(all(r["forced"] == forced for r in expected), label + " fixed continuation")
            if mode == "direct":
                require(all((a == "R") == (b == "R") for r in expected
                            for a, b in zip(r["actions"], actual, strict=True)), label + " fixed entry")
            if report is not None:
                observed = report["arms"][source][mode]["traces"]
                require(type(observed) is list and len(observed) == len(expected), label + " trace count")
                for j, (row, target) in enumerate(zip(observed, expected, strict=True)):
                    require(type(row) is dict and type(row.get("count")) is int and row == target,
                            f"{label} trace {j}")
            n = sum(row["count"] for row in expected)
            average = sum(Fraction(row["mean"])*row["count"] for row in expected) / n
            summary[source][mode] = dict(assignments=n, traces=len(expected),
                                         action_sequences=len({r["actions"] for r in expected}),
                                         linked_minus_mean=str(baseline-average))
    return summary


if __name__ == "__main__":
    if len(sys.argv) > 2:
        raise SystemExit("Usage: python -B -S check_credit.py [REPORT.json]")
    submitted = json.loads(Path(sys.argv[1]).read_bytes()) if len(sys.argv) == 2 else None
    print(json.dumps(verify(submitted), indent=2, sort_keys=True))
