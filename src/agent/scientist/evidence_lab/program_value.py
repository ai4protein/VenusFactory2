"""Exact one-revision value for offline literature screening.

Integrate the pair law in active_screening.draw, not a finite set of seeds.
Only this scorer accepts complete labels. The sampler sees ranks and the
editor and gate use signals from the two positions in each realized draw.
"""
from fractions import Fraction as Q

from .active_screening import PAIRS, Program, Versions, tickets
from .reading_editor import Pool, Rule, blend


def _split(rows):
    if type(rows) is not list or len(rows) != 8:
        raise ValueError("Expected eight rows per pool")
    if not all(type(row) is list and len(row) == 7
               and type(row[-1]) is int and row[-1] in (0, 1) for row in rows):
        raise ValueError("Expected six ranks followed by one binary label")
    return Pool(tuple(tuple(row[:6]) for row in rows)), tuple(row[-1] for row in rows)


def _law(weights):
    # Exact integer masses: 1/112 + 3*w_i*w_j/(4*z) for each unordered pair.
    products = [weights[i] * weights[j] for i, j in PAIRS]
    z = sum(products)
    masses = [z + 84 * product for product in products]
    total = 112 * z
    inclusion = [0] * 8
    for (i, j), mass in zip(PAIRS, masses):
        inclusion[i] += mass
        inclusion[j] += mass
    return masses, total, tuple(Q(x, total) for x in inclusion)


def _offer(program, active, pool, pair, labels, pi) -> Rule:
    # Specialize propose to one observation pair and the initial Versions.
    # In a single column (a permutation), exactly the ranks 6 and 7 are read.
    i, j = pair
    wi = Q(2 * labels[0] - 1, 2) / pi[i]
    wj = Q(2 * labels[1] - 1, 2) / pi[j]
    left, right = pool.ranks[i], pool.ranks[j]
    support = []
    for k, (a, b) in enumerate(zip(left, right)):
        association = ((2 * a - 7) * wi + (2 * b - 7) * wj) / 14
        lift = ((a >= 6) - (left[5] >= 6)) * wi + ((b >= 6) - (right[5] >= 6)) * wj
        prior = Q(active.weights[k], 120)
        score = program.value("edit", j=k + 1, q=prior, p=prior, x=association,
                              l=lift, n=1, e=0, f=0, w=0)
        support.append(round(1000000 * score))
    return blend(active, tuple(support), 60)


def _audit(program, state, pool, labels, offer, shortlist):
    weights = tickets(program, pool, state, offer)
    masses, total, pi = _law(weights)
    held = state.active.choose(pool)
    change = tuple(int(i in shortlist) - int(i in held) for i in range(8))
    variation = Q(sum(map(abs, change)), 4)
    eligible = offer != state.active
    decisions = {}
    hits = adopted = 0
    for (i, j), mass in zip(PAIRS, masses):
        hits += mass * (labels[i] + labels[j])
        if not eligible:
            continue
        # With no earlier rule the rollback gain and all delayed errors are
        # zero. A tied gate score keeps the incumbent.
        covered = abs(change[i]) + abs(change[j])
        gain = (Q(change[i] * (2 * labels[i] - 1), 2) / pi[i]
                + Q(change[j] * (2 * labels[j] - 1), 2) / pi[j])
        key = gain, covered
        if key not in decisions:
            score = program.value("gate", g=gain, c=abs(gain), v=variation, m=covered,
                                  n=1, t=0, z=0, e=0, f=0, w=0)
            decisions[key] = score > 0
        if decisions[key]:
            adopted += mass
    return Q(hits, total), Q(adopted, total)


def exact(program: Program, pools: list[list[list[int]]]) -> tuple[Q, Q, Q, Q]:
    """Return expected proposal, check and terminal hits, and adoption probability.

    Supply three lists of eight rows. Each row contains six ranks followed by
    one binary label. Each rank column is a permutation of 0 through 7.
    The first two pools fund one request apiece, starting from Versions().
    The final pool scores the retained rule on two positions without feedback.
    """
    if type(program) is not Program or type(pools) is not list or len(pools) != 3:
        raise ValueError("Expected a Program and three pools")
    (first, y), (second, z), (last, target) = map(_split, pools)
    state = Versions()
    masses, total, pi = _law(tickets(program, first, state))
    baseline = sum(target[i] for i in state.active.choose(last))
    proposals = 0
    checks = final_change = adoption = Q()
    audits = {}
    for pair, mass in zip(PAIRS, masses):
        i, j = pair
        proposals += mass * (y[i] + y[j])
        offer = _offer(program, state.active, first, pair, (y[i], y[j]), pi)
        shortlist = tuple(sorted(offer.choose(second)))
        # Only membership and eligibility affect sampling and gating here.
        # Equal check shortlists can still rank the terminal pool differently.
        key = shortlist, offer != state.active
        if key not in audits:
            audits[key] = _audit(program, state, second, z, offer, shortlist)
        expected, probability = audits[key]
        checks += mass * expected
        adoption += mass * probability
        if probability:
            delta = sum(target[k] for k in offer.choose(last)) - baseline
            final_change += mass * probability * delta
    return (Q(proposals, total), checks / total,
            baseline + final_change / total, adoption / total)
