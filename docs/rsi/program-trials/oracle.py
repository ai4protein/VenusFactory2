"""Exact, independent enumeration of one three-pool screening episode.

The caller supplies validated program JSON and pools of eight rows. Each row
has six permutation ranks and a binary outcome. A fresh episode starts at
column six. No random seeds or sampled histories enter this calculation.
"""

from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
from importlib.util import module_from_spec, spec_from_file_location
from itertools import combinations
from pathlib import Path


_source = Path(__file__).resolve().parent.parent / "selective-review" / "independent.py"
_spec = spec_from_file_location("_independent_screening", _source)
_ref = module_from_spec(_spec)
_spec.loader.exec_module(_ref)

_START = (0, 0, 0, 0, 0, 120)
_PAIRS = tuple(combinations(range(8), 2))
_ZERO = F(0)
_ONE = F(1)


def _freeze(expression):
    if isinstance(expression, (list, tuple)):
        return tuple(_freeze(x) for x in expression)
    return expression


def _unpack(pool):
    return tuple(tuple(row[:6]) for row in pool), tuple(row[6] for row in pool)


@lru_cache(maxsize=8192)
def _law(sample, ranks, offered):
    # With no predecessor, the rollback list is the incumbent's list.
    hold = _ref._pair(ranks, _START)
    tickets = []
    for i, row in enumerate(ranks):
        h = F(i in hold)
        a = h if offered is None else F(i in offered)
        env = dict(h=h, a=a, r=h, b=F(offered is not None), d=abs(h-a),
                   u=F(sum(v >= 6 for v in row), 6), v=F(max(row)-min(row), 7))
        tickets.append(min(16, max(1, int(_ref._eval(sample, env)))))
    # The uniform quarter and the product-weighted three quarters are
    # distributions over unordered pairs, not two sequential ticket draws.
    products = [tickets[i]*tickets[j] for i, j in _PAIRS]
    z = sum(products)
    mass = tuple(z + 84*x for x in products)
    total = 112*z
    coverage = [0]*8
    for (i, j), n in zip(_PAIRS, mass):
        coverage[i] += n
        coverage[j] += n
    return mass, total, tuple(coverage)


def _statistics(law, labels):
    _, total, coverage = law
    expected = F(sum(c*y for c, y in zip(coverage, labels)), total)
    signed = tuple(F((2*y-1)*total, 2*c) for y, c in zip(labels, coverage))
    return expected, signed


@lru_cache(maxsize=4096)
def _offers(sample, edit, ranks, labels):
    law = _law(sample, ranks, None)
    first, signed = _statistics(law, labels)
    hold = _ref._pair(ranks, _START)
    delay = dict(e=_ZERO, f=_ZERO, w=_ZERO)
    groups = Counter()
    for (i, j), n in zip(_PAIRS, law[0]):
        observations = ((i, signed[i]), (j, signed[j]))
        blocks = [(ranks, hold, observations)]
        candidate = _ref._proposal(edit, _START, None, blocks, delay)
        groups[candidate] += n
    return first, law[1], tuple(groups.items())


@lru_cache(maxsize=32768)
def _yes(gate, gain, seen, differing):
    # One check pool. The unused alternative is the incumbent, with gain 0.
    env = dict(t=_ZERO, z=_ZERO, e=_ZERO, f=_ZERO, w=_ZERO,
               n=_ONE, g=gain, c=abs(gain), m=F(seen), v=F(differing, 4))
    return _ref._eval(gate, env) > 0


@lru_cache(maxsize=8192)
def _check_pool(sample, gate, ranks, labels, offered, eligible):
    law = _law(sample, ranks, offered)
    second, signed = _statistics(law, labels)
    if not eligible:
        return second, _ZERO
    hold = _ref._pair(ranks, _START)
    direction = tuple(int(i in offered)-int(i in hold) for i in range(8))
    changed = len(hold ^ offered)
    credit = tuple(d*x for d, x in zip(direction, signed))
    accept = 0
    for (i, j), n in zip(_PAIRS, law[0]):
        if _yes(gate, credit[i]+credit[j], abs(direction[i])+abs(direction[j]), changed):
            accept += n
    return second, F(accept, law[1])


def exact(code, pools):
    """Return expected proposal, check, and terminal hits and adoption probability."""
    sample, edit, gate = (_freeze(code[k]) for k in ("sample", "edit", "gate"))
    early, (check, y), (test, z) = map(_unpack, pools)
    first, total, options = _offers(sample, edit, *early)
    base = sum(z[i] for i in _ref._pair(test, _START))
    check_sum = changes = accepted = _ZERO
    for candidate, mass in options:
        # Equal check lists have equal check laws. Distinct weight vectors
        # can nevertheless produce different terminal lists or eligibility.
        offered = _ref._pair(check, candidate)
        second, probability = _check_pool(sample, gate, check, y, offered, candidate != _START)
        check_sum += mass * second
        accepted += mass * probability
        new = sum(z[i] for i in _ref._pair(test, candidate))
        changes += mass * probability * (new-base)
    return first, check_sum/total, base + changes/total, accepted/total
