"""What do two partial readings actually establish? Scoring only."""
from collections import Counter
from fractions import Fraction as Q
from itertools import combinations

from rounds import need

PAIRS = tuple(combinations(range(8), 2))
SCALE = 1000000


def bounds(choices, pair, labels):
    """Sharp bounds on the total signed hit difference for one pool."""
    alternative, actual = choices
    need(len(alternative) == len(actual) == len(set(pair)) == len(labels) == 2)
    observed = dict(zip(pair, labels))
    signed = sum(y*((i in alternative)-(i in actual)) for i,y in observed.items())
    return (signed-len(actual-alternative-observed.keys()),
            signed+len(alternative-actual-observed.keys()))


def law(choices, tickets, labels):
    """Distribution of the two-pool mean's contribution from this pool."""
    alternative, actual = choices
    need(len(tickets) == len(labels) == 8)
    z = sum(tickets[i]*tickets[j] for i,j in PAIRS)
    den = 112*z
    probability = [7*z+84*w*(sum(tickets)-w) for w in tickets]
    weighted = [Q(den*(2*y-1)*((i in alternative)-(i in actual)), 4*probability[i])
                for i, y in enumerate(labels)]
    counts = Counter()
    for i,j in PAIRS:
        counts[weighted[i]+weighted[j]] += z+84*tickets[i]*tickets[j]
    need(sum(counts.values()) == den)
    return counts, den


def exact(first, second):
    """Condition on the two inherited lists, ticket vectors and both complete pools."""
    (a, za), (b, zb) = first, second
    den = za*zb
    avg = sum(x*Q(w,za) for x,w in a.items()) + sum(y*Q(w,zb) for y,w in b.items())
    chance, pos = 0, Q()
    for x, u in a.items():
        for y, v in b.items():
            if x+y > 0:
                chance += u*v
                pos += (x+y)*(u*v)
    return avg, Q(chance, den), pos/den


def coverage(proposals, readings):
    """Can the design ever identify this positive part without bias?"""
    widths = [len(a ^ b) for a,b in proposals]
    probability = Q(1)
    seen = True
    for (a,b), reading in zip(proposals, readings, strict=True):
        need(len(a) == len(b) == 2)
        differing = a ^ b
        req = reading.request
        seen = seen and differing <= set(req.pair)
        if len(differing) > 2:
            probability = Q(0)
        elif differing:
            i,j = differing
            w = req.weights
            z = sum(w[x]*w[y] for x,y in PAIRS)
            probability *= Q(z + 84*w[i]*w[j],112*z)
    need((probability>0) == (max(widths)<=2) and (not seen or probability>0))
    return dict(comparison=int(any(widths)), impossible=int(not probability),
                reallocatable=int(not probability and sum(widths)<=4),
                complete=int(seen and any(widths)),
                complete_mass=round(SCALE*probability) if any(widths) else 0)


def measure(rows, proposals, readings, truth, signal):
    """Flat integers. Round per path, after exact enumeration."""
    limits, distributions = [], []
    for pool, comparison, reading in zip(rows, proposals, readings, strict=True):
        request = reading.request
        labels = [r[6] for r in pool]
        need(tuple(labels[i] for i in request.pair) == reading.labels)
        limits.append(bounds(comparison, request.pair, reading.labels))
        distributions.append(law(comparison, request.weights, labels))
    low, high = map(sum,zip(*limits))
    mean, chance, clipped = exact(*distributions)
    need(low <= truth <= high and mean == Q(truth,2) and clipped >= max(0,mean))
    return dict(**coverage(proposals, readings), certain=int(low>0), unresolved=int(low<=0<high),
                certain_alarm=int(low>0 and signal), refuted_alarm=int(high<=0 and signal),
                alarm_mass=round(SCALE*chance),
                false_mass=round(SCALE*chance) if truth<=0 else 0,
                missed_mass=round(SCALE*(1-chance)) if truth>0 else 0,
                excess=round(SCALE*(clipped-max(0,mean))))
