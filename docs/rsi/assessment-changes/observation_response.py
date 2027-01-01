"""Evaluate dependence on earlier outcomes without opening a later target outcome."""
from collections import Counter
from hashlib import sha256
from itertools import product
from math import prod
import sys

import editions as e
from editions import HERE, need, pack
import evaluation_gate as gate
import feedback as f
import monthly
import terminal_paths
import verify_terminal as peer


PROTOCOL = "9859d5b841117211768a4ea0f92589abc1f0efc026037583ad980b50af1c9171"
FILES = ("OBSERVATIONS.md", "observation_response.py", "conditional_gain.py", "test_conditional_gain.py")
PROOF = HERE / "response.lock"
PATTERNS = tuple(product((0, 1), repeat=4))
CASES = monthly.histories()[1:]
COLUMNS = ("n", "variable", "span", "bit1", "bit2", "bit3", "bit4", "position", "uniform")


def methods():
    e.read(HERE / FILES[0], PROTOCOL)
    return e.ledger(HERE / name for name in FILES)


def weighted(predictions, priors):
    """Exact product weights for all 16 vectors, then one rounding step."""
    weights = [prod(p if bit else 1000-p for bit, p in zip(pattern, priors, strict=True))
               for pattern in PATTERNS]
    need(len(predictions) == 16 and min(weights) > 0 and sum(weights) == 1000**4)
    return (e.averaged(sum(p*w for p, w in zip(predictions, weights, strict=True)), sum(weights)),
            e.averaged(sum(predictions), 16))


def reduce_pairs(predictions, priors):
    """Integrate one bit at a time from right to left, without intermediate rounding."""
    def mean(rates):
        layer, scale = list(predictions), 1
        for r in reversed(rates):
            layer = [(1000-r)*a+r*b for a, b in zip(layer[::2], layer[1::2], strict=True)]
            scale *= 1000
        need(len(layer) == 1)
        return (layer[0]+scale//2)//scale
    return mean(priors), mean([500]*4)


def using_scientist(episode, rule):
    target = episode.cases[4]
    earlier = episode.cases[:4]
    values = [f.q.forecast(rule, tuple(zip(earlier, z, strict=True)), target) for z in PATTERNS]
    cold = f.q.forecast(rule, (), target)
    blind = weighted(values, [c.grouped for c in earlier])
    return cold, values, blind


def using_oracle(episode, rule):
    inputs = peer.oracle.view(episode.cases)
    values = []
    fixed = set()
    for code in range(16):
        bits = tuple(map(int, f"{code:04b}"))
        a, b, _, _ = peer.oracle.predict(inputs, bits, rule)
        fixed.add(a[-1])
        values.append(b[-1])
    need(len(fixed) == 1)
    blind = reduce_pairs(values, [row[2] for row in inputs[:4]])
    return fixed.pop(), values, blind


def responsive(values):
    """Count each sensitive position once, in chronological order."""
    return [int(any(values[j] != values[j ^ bit] for j in range(16))) for bit in (8, 4, 2, 1)]


def check(episode, baseline, cold, values, blind):
    need(len(values) == 16 and len(blind) == 2)
    need(all(e.integer(v, 10, 990) for v in (cold, *values, *blind)))
    actual = values[PATTERNS.index(tuple(episode.known))]
    need(baseline["C"] == cold and baseline["D"] == actual, "different C or D")
    lo, hi = min(values), max(values)
    need(all(lo <= v <= hi for v in blind))
    flags = responsive(values)
    need(bool(sum(flags)) == (hi > lo))
    counts = (1, int(lo != hi), hi-lo, *flags, *(int(p != actual) for p in blind))
    return [cold, actual, *blind], counts


def arm(name):
    _, _, group, number = name.split("-")
    return group+".G"+number


GROUPS = tuple(sorted(set(map(arm, CASES))))


def validate(counts, n):
    need(set(counts) == set(GROUPS) and len(counts) == 15)
    for row in counts.values():
        need(set(row) == set(COLUMNS) and all(type(t) is int for t in row.values()))
        need(row["n"] == n*12 and 0 <= row["variable"] <= row["n"])
        need(row["variable"] <= row["span"] <= 980*row["variable"])
        need(all(0 <= row[k] <= row["variable"] for k in COLUMNS[3:]))
        need(sum(row[k] for k in COLUMNS[3:7]) >= row["variable"])


def forecasters(public, alternate):
    if alternate:
        return {k: peer.fallback(v) for k, v in peer.registry(public).items()}
    return {k: f.current(tuple(f.p.Rule.parse(r) if r else None for r in v))
            for k, v in terminal_paths.histories(public).items()}


def project(programs, episodes, records, alternate):
    compute = using_oracle if alternate else using_scientist
    need(set(programs) == set(CASES))
    scores, counts = [], {g: Counter() for g in GROUPS}
    experiment, source, length = sha256(), sha256(), 0
    for j, (ep, (original, raw)) in enumerate(zip(episodes, records, strict=True)):
        need(j == original["index"] and set(original["programs"]) == set(programs))
        source.update(raw)
        length += len(raw)
        line = []
        for key in CASES:
            ref = original["programs"][key]["forecasts"]
            cold, values, blind = compute(ep, programs[key])
            prediction, stats = check(ep, ref, cold, values, blind)
            line.append(prediction)
            counts[arm(key)].update(dict(zip(COLUMNS, stats, strict=True)))
            experiment.update(pack([j, key, values]))
        scores.append(line)
    need(len(episodes) == len(scores))
    validate(counts, len(scores))
    return scores, counts, experiment.hexdigest(), source.hexdigest(), length


def private():
    return e.private() / "response.local"


def calculate(replay, create):
    if create:
        gate.ensure_closed(4)
        for p in (private(), PROOF):
            need(not p.exists() and not p.is_symlink(), "earlier response projection")
    sources = methods()
    sealed = gate.certified(replay)
    status = sealed["projection"]
    public, _, _, episodes, _, _ = gate.released(sealed["observations"])
    need(len(episodes) == 230 and gate.ledger.receipt(public) == status["writing"])
    records = gate.ledger.stream(gate.files()[1])
    result = project(forecasters(public, not create), episodes, records, not create)
    scores, counts, digest, source, size = result
    need(source == status["sha256"] and size == status["bytes"])
    if create:
        gate.ensure_closed(4)
    key = gate.plan.save(private(), scores, create)
    info = dict(replay=replay, predictions=source, scripts=sources, patterns=digest, averaged=key,
                cases=len(CASES), manuscripts=len(scores), vectors=len(scores)*len(CASES)*16, counts=counts)
    return gate.plan.save(PROOF, info, create)


if __name__ == "__main__":
    need(__debug__ and len(sys.argv) == 3 and sys.argv[1] in ("--record", "--check"))
    sys.addaudithook(e.offline)
    print("response", calculate(gate.plan.schedule.digest(sys.argv[2]), sys.argv[1] == "--record"))
