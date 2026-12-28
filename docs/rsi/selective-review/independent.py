"""Independent replay of one frozen selective reading round, with exact scores."""

from fractions import Fraction as F
from functools import lru_cache
from importlib.util import module_from_spec, spec_from_file_location
from operator import add, mul, sub
from pathlib import Path


_spec = spec_from_file_location("_reading_design", Path(__file__).with_name("design_check.py"))
_design = module_from_spec(_spec)
_spec.loader.exec_module(_design)
_probabilities = lru_cache(maxsize=4096)(_design.probabilities)


def _ratio(a, b):
    return F() if abs(b) * 1000000 < 1 else a / b


_BINARY = dict(add=add, sub=sub, div=_ratio, mul=mul, min=min, max=max)


def _eval(tree, values):
    if isinstance(tree, str):
        return values[tree]
    if type(tree) in (int, float):
        return F(str(tree))
    op, arg, *rest = tree
    v = _eval(arg, values)
    if op == "ifpos":
        return _eval(rest[0] if v > 0 else rest[1], values)
    if op == "abs":
        return abs(v)
    out = _BINARY[op](v, _eval(rest[0], values))
    return max(F(-32), min(out, F(32)))


@lru_cache(maxsize=16384)
def _pair(matrix, weights):
    totals = [sum(r * w for r, w in zip(row, weights, strict=True)) for row in matrix]
    return frozenset(sorted(range(8), key=lambda i: (-totals[i], i))[:2])


def _read(entry, current):
    matrix, tickets, _, pair, bits = entry
    ranks = tuple(map(tuple, matrix))
    inclusion = _probabilities(tuple(tickets))
    seen = tuple((i, F(2 * y - 1, 2) / inclusion[i]) for i, y in zip(pair, bits, strict=True))
    return ranks, _pair(ranks, current), seen


def _contrast(blocks, alternative):
    total, absolute = F(), F()
    sampled = differing = 0
    for ranks, current, seen in blocks:
        new = _pair(ranks, alternative)
        delta = F()
        differing += len(new ^ current)
        for i, weight in seen:
            direction = int(i in new) - int(i in current)
            sampled += abs(direction)
            delta += weight * direction
        total += delta
        absolute += abs(delta)
    count = len(blocks)
    return dict(g=total / count, c=absolute / count, m=F(sampled),
                v=F(differing, 4 * count), n=F(count))


def _proposal(expr, current, previous, blocks, delayed):
    # The input columns are permutations. Scores 6 and 7 select exactly
    # the two articles the corresponding single-column rule would choose.
    supports = []
    for j, old_weight in enumerate(current):
        assoc, lift = F(), F()
        for ranks, holding, seen in blocks:
            for i, b in seen:
                rank = ranks[i][j]
                assoc += b * F(2 * rank - 7, 14)
                lift += b * (int(rank >= 6) - int(i in holding))
        env = dict(j=F(j + 1), q=F(old_weight, 120), p=F((previous or current)[j], 120),
                   x=assoc / len(blocks), l=lift / len(blocks), n=F(len(blocks)), **delayed)
        supports.append(max(0, round(_eval(expr, env) * 1000000)))
    mass = sum(supports)
    if not mass:
        return current
    parts = [divmod(mass * w + 120 * s, 2 * mass)
             for w, s in zip(current, supports, strict=True)]
    weights = [v for v, _ in parts]
    by_remainder = sorted(range(6), key=lambda j: (-parts[j][1], j))
    for j in by_remainder[:120 - sum(weights)]:
        weights[j] += 1
    return tuple(weights)


def one(program, active, stack, last, history, split, gate=None):
    """Recompute a proposal and action with the recorded sampling probabilities.

    The origin sampler may differ from the policy, so this function never
    regenerates tickets. Only the gate tree is read from an optional override.
    """
    current = tuple(active)
    previous = tuple(stack[-1]) if stack else None
    early = [_read(row, current) for row in history[:split]]
    delayed = dict(e=F(), f=F(), w=F())
    if last is not None:
        action, displaced, offer = last
        counterfactual = offer if action == "hold" else displaced
        estimate = _contrast(early, tuple(counterfactual))["g"]
        delayed[{"adopt": "e", "hold": "f", "revert": "w"}[action]] = max(F(), estimate)
    candidate = _proposal(program["edit"], current, previous, early, delayed)
    later = [_read(row, current) for row in history[split:]]
    stats = [_contrast(later, rule) for rule in (candidate, previous or current)]
    gate_expr = (program if gate is None else gate)["gate"]
    options = [("hold", F())]
    for i, action in enumerate(("adopt", "revert")):
        if i == 0 and candidate in (current, previous):
            continue
        if i == 1 and previous is None:
            continue
        env = dict(t=F(i), z=stats[1-i]["g"], **delayed, **stats[i])
        options.append((action, _eval(gate_expr, env)))
    return list(candidate), max(options, key=lambda item: item[1])[0]


def validate_sampler(sampler, active, stack, history, split, proposal):
    """Verify tickets and draws. The caller checks derivation of session seeds."""
    for index, (matrix, recorded, seed, pair, _) in enumerate(history):
        ranks = tuple(map(tuple, matrix))
        checking = index >= split
        hold = _pair(ranks, tuple(active))
        new = _pair(ranks, tuple(proposal)) if checking else hold
        old = _pair(ranks, tuple(stack[-1])) if stack else hold
        expected = []
        for i, row in enumerate(ranks):
            h, a, r = (F(int(i in selected)) for selected in (hold, new, old))
            env = dict(h=h, a=a, r=r, b=F(int(checking)), d=abs(h-a) + abs(h-r),
                       u=F(sum(x >= 6 for x in row), 6), v=F(max(row)-min(row), 7))
            expected.append(min(16, max(1, int(_eval(sampler["sample"], env)))))
        if expected != list(recorded) or any(type(t) is not int for t in recorded):
            raise ValueError(f"Ticket mismatch at pool {index}")
        if type(seed) is not int or not 0 <= seed < 2**64:
            raise ValueError(f"Invalid seed at pool {index}")
        if tuple(pair) != _design.sample(expected, seed):
            raise ValueError(f"Draw mismatch at pool {index}")
