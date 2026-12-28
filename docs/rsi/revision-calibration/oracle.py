"""Independent exact checker for anonymous revision choices.

The only labels passed here are the feedback and check labels. The expression
interpreter caches public arithmetic and small feature vectors, never pools.
"""

from fractions import Fraction
from functools import lru_cache
import json
import operator


_FIELDS = ("action", "current", "proposal", "previous", "weights", "evidence")
_ARITY = {"ifpos": 3, "abs": 1, "add": 2, "sub": 2, "mul": 2,
          "div": 2, "max": 2, "min": 2}
_BINARY = {"add": operator.add, "sub": operator.sub, "mul": operator.mul,
           "min": min, "max": max}
_SMALL = Fraction(1, 1_000_000)


def _require(condition):
    if not condition:
        raise ValueError("Invalid anonymous decision input")


@lru_cache(maxsize=512)
def _compile(source, names):
    # Tag literals to keep integral Fractions distinct from variable slots
    # even in cached tuples (Fraction(1) compares equal to the integer 1).
    code = []

    def visit(node, depth):
        _require(depth <= 8)
        if type(node) is str:
            _require(len(node) == 1 and node in names)
            code.append(names.index(node))
        elif type(node) in (int, float):
            value = Fraction(str(node))
            _require(abs(value) <= 8 and 1_000_000 % value.denominator == 0)
            code.append((value,))
        else:
            _require(type(node) is list and node and _ARITY.get(node[0]) == len(node) - 1)
            for child in node[1:]:
                visit(child, depth + 1)
            code.append(node[0])
        _require(len(code) <= 48)

    visit(json.loads(source), 1)
    return tuple(code)


@lru_cache(maxsize=32768)
def _score(code, inputs):
    values = []
    for step in code:
        if type(step) is int:
            values.append(inputs[step])
        elif type(step) is tuple:
            values.append(step[0])
        elif step == "abs":
            values[-1] = abs(values[-1])
        elif step == "ifpos":
            # Both branch results are total, side-effect-free arithmetic.
            no, yes, condition = values.pop(), values.pop(), values.pop()
            values.append(yes if condition > 0 else no)
        else:
            b, a = values.pop(), values.pop()
            if step == "div":
                value = 0 if abs(b) < _SMALL else Fraction(a, b)
            else:
                value = _BINARY[step](a, b)
            values.append(min(32, max(-32, value)))
    return values[0]


def _mask(indices):
    return sum(1 << i for i in indices)


def _observed(pool):
    _require(type(pool) in (list, tuple) and len(pool) == 2)
    labels = pool[1]
    _require(type(labels) in (list, tuple) and len(labels) == 8)
    _require(all(type(y) is int and y in (0, 1) for y in labels))
    return _mask(i for i, y in enumerate(labels) if y)


def _heads(ranks):
    _require(type(ranks) in (tuple, list) and len(ranks) == 4)
    for order in ranks:
        _require(type(order) in (tuple, list) and len(order) == 8)
        _require(all(type(i) is int for i in order) and sorted(order) == list(range(8)))
    return tuple(tuple(order[:2]) for order in ranks)


def _candidate(ranks, weights):
    # Minimize weighted zero-based position. Index breaks exact ties.
    cost = [sum(w * order.index(i) for w, order in zip(weights, ranks))
            for i in range(8)]
    return tuple(sorted(range(8), key=cost.__getitem__)[:2])


def _compute(program, feedback, check_pool, terminal):
    _require(type(program) is dict and set(program) == {"mix", "gate"})
    mix = _compile(json.dumps(program["mix"], allow_nan=False), "xaiwbcl")
    gate = _compile(json.dumps(program["gate"], allow_nan=False), "uvdalrs")
    labels = (_observed(feedback), _observed(check_pool))
    ranks = (feedback[0], check_pool[0], terminal)
    heads = tuple(map(_heads, ranks))
    first, last = (tuple(map(_mask, heads[t])) for t in (0, 2))
    hits = [(mask & labels[0]).bit_count() for mask in first]
    displaced = int(hits[0] < hits[2])
    incumbent = 2 * displaced
    weights = []
    for j, mask in enumerate(first):
        agreement = sum((mask & other).bit_count() for other in first)
        one_hot = tuple(int(k == j) for k in range(4))
        fields = (hits[j], Fraction(agreement, 4), int(j == incumbent), *one_hot)
        value = _score(mix, fields)
        weights.append(min(16, max(0, (2 * value + 1) // 2)))

    current = tuple(pool[incumbent] for pool in heads)
    earlier = tuple(pool[0] for pool in heads) if displaced else None
    contributors = [j for j, w in enumerate(weights) if w]
    new = None
    if len(contributors) >= 2 or (contributors and contributors[0] not in (0, incumbent)):
        new = tuple(_candidate(pool, weights) for pool in ranks)

    # Compute deltas from pair membership masks. The recorded agreement
    # numerator is signed and unscaled. Only the gate sees it divided by four.
    base = tuple(map(_mask, current))
    evidence = []
    votes = [(0, "retain")]
    for restore, option in enumerate((new, earlier)):
        if option is None:
            evidence.append(None)
            continue
        alternative = tuple(map(_mask, option))
        gain = tuple((alternative[t] & y).bit_count() - (base[t] & y).bit_count()
                     for t, y in enumerate(labels))
        moved = (alternative[2] ^ base[2]).bit_count() // 2
        contacts = [(alternative[2] & col).bit_count() - (base[2] & col).bit_count()
                    for col in last]
        features = (*gain, moved, sum(contacts), contacts[3], restore, displaced)
        evidence.append(features)
        inputs = (*features[:3], Fraction(features[3], 4), *features[4:])
        votes.append((_score(gate, inputs), "rollback" if restore else "accept"))
    action = max(votes, key=operator.itemgetter(0))[1]
    return (action, current[2], new and new[2], earlier and earlier[2],
            tuple(weights), tuple(evidence))


def _normalize(value):
    if type(value) in (tuple, list):
        return tuple(map(_normalize, value))
    _require(value is None or type(value) in (str, int))
    return value


def check(program_dict, feedback, check_pool, terminal_ranks, choice) -> None:
    """Check a Choice instance or a JSON projection of its six fields."""
    try:
        expected = _compute(program_dict, feedback, check_pool, terminal_ranks)
        for field, target in zip(_FIELDS, expected, strict=True):
            actual = choice[field] if isinstance(choice, dict) else getattr(choice, field)
            if _normalize(actual) != target:
                raise ValueError("Decision mismatch in " + field)
    except (TypeError, AttributeError, KeyError, IndexError, OverflowError, RecursionError):
        raise ValueError("Malformed anonymous decision") from None
