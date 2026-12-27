"""Exact hindsight accounting for a fixed sequence of matched offers.

Do not use these values to make a live decision. A changed parent would often
change the proposals a writer generates. This calculation holds them fixed.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import lcm


def _label(x):
    if type(x) is not str or not x.strip() or len(x)>128:
        raise ValueError("Expected a nonempty method label")
    return x


@dataclass(frozen=True, slots=True)
class CalendarOffer:
    """All four windows have the same number of slots within an offer.

    Supply measurements for the start and each method available through
    this round, once per label. Never pad an unobserved method with zeros.
    None denotes a missing submission. A duplicate remains a real label.
    """

    slots: int
    proposal: str | None
    measurements: tuple[tuple[str, tuple[int, int, int, int]], ...]

    def __post_init__(self):
        if type(self.slots) is not int or self.slots < 1:
            raise ValueError("Expected a positive stage budget")
        if self.proposal is not None:
            _label(self.proposal)
        if type(self.measurements) is not tuple or not self.measurements:
            raise ValueError("Expected complete measurements")
        seen = set()
        for item in self.measurements:
            if type(item) is not tuple or len(item) != 2:
                raise ValueError("Expected a method and its four counts")
            name,counts = item
            if _label(name) in seen:
                raise ValueError("Duplicate method")
            if (type(counts) is not tuple or len(counts) != 4 or
                    any(type(x) is not int or not 0 <= x <= self.slots for x in counts)):
                raise ValueError("Invalid stage hits")
            seen.add(name)
        if self.proposal is not None and self.proposal not in seen:
            raise ValueError("Unmeasured proposal")


@dataclass(frozen=True, slots=True)
class Attribution:
    parent: str
    proposal: str | None
    stages: int
    earned: int
    continuation: int
    immediate: tuple[int, ...]
    horizon: tuple[int, ...]
    local_costs: tuple[int, ...]
    path_costs: tuple[int, ...]

    @property
    def reached(self):
        return len(self.immediate)


@dataclass(frozen=True, slots=True)
class PathAudit:
    """All scores are integer hits after multiplication by scale per round."""

    scale: tuple[int, ...]
    slots: int
    observed: int
    stay: int
    advance: int
    best: int
    myopic_low: int
    myopic_high: int
    timeline: tuple[Attribution, ...]


def _advantages(b,c,d):
    second = c + max(0,d)
    return b + max(0,second), second, d


def _costs(values,stages):
    # Only the first refusal and earlier advances can incur losses.
    parts = [0]*6
    for j,amount in enumerate(values):
        if j < stages:
            parts[2*j+1] = max(0,-amount)
        else:
            parts[2*j] = max(0,amount)
            break
    return tuple(parts)


def audit_path(start: str, offers: tuple[CalendarOffer, ...], stages: tuple[int, ...],
               *, equal_rounds: bool = False) -> PathAudit:
    """Compare observed, greedy and hindsight paths under the same offers.

    stages counts consecutive windows assigned to the proposal after the
    preliminary window. Only a count of three carries the proposal forward.
    A rate in hits per 100 slots is 100 * score / result.slots in either mode.
    """
    _label(start)
    if (type(offers) is not tuple or not offers or type(stages) is not tuple or
            len(offers) != len(stages) or type(equal_rounds) is not bool):
        raise ValueError("Expected matching nonempty sequences")
    if any(type(x) is not CalendarOffer for x in offers):
        raise ValueError("Expected matched offers")
    if any(type(k) is not int or not 0 <= k <= 3 for k in stages):
        raise ValueError("Invalid stage count")
    common = lcm(*(x.slots for x in offers)) if equal_rounds else None
    scale = tuple(1 if common is None else common//x.slots for x in offers)
    available = {start}
    chain = []
    current = start
    for row,k,w in zip(offers,stages,scale,strict=True):
        q = row.proposal
        if k and q in (None,current):
            raise ValueError("Missing or duplicate offer cannot advance")
        hits = {name:tuple(n*w for n in counts) for name,counts in row.measurements}
        extra = set() if q is None else {q}
        if set(hits) != available | extra:
            raise ValueError("Require every available method and no future methods")
        chain.append((current,q,k,hits,tuple(sorted(available))))
        available.update(extra)
        if k == 3:
            current = q

    # Entries hold optimum, worst greedy tie, best greedy tie, never, always.
    after = {p:(0,0,0,0,0) for p in available}
    timeline = []
    for parent,q,chosen,hits,parents in reversed(chain):
        before = {}
        for p in parents:
            base = sum(hits[p])
            if q in (p,None):
                before[p] = tuple(base + score for score in after[p])
                if p == parent:
                    timeline.append(Attribution(p,q,0,base,0,(),(),(0,)*6,(0,)*6))
                continue
            b,c,d = (hits[q][j]-hits[p][j] for j in (1,2,3))
            paid = (base,base+b,base+b+c,base+b+c+d)
            tail = (after[p],)*3 + (after[q],)
            now = max(paid)
            greedy = [t for t,x in enumerate(paid) if x == now]
            optimum = max(x+t[0] for x,t in zip(paid,tail,strict=True))
            before[p] = (optimum, now+min(tail[t][1] for t in greedy),
                         now+max(tail[t][2] for t in greedy),
                         base+after[p][3], paid[3]+after[q][4])
            if p != parent:
                continue
            delta = after[q][0]-after[p][0]
            local,full = _advantages(b,c,d),_advantages(b,c,d+delta)
            reached = min(chosen+1,3)
            detail = Attribution(p,q,chosen,paid[chosen],delta,local[:reached],full[:reached],
                                 _costs(local,chosen),_costs(full,chosen))
            if (sum(detail.local_costs) != now-paid[chosen] or
                    sum(detail.path_costs) != optimum-paid[chosen]-tail[chosen][0]):
                raise ArithmeticError("Decision attribution failed")
            timeline.append(detail)
        after = before
    best,low,high,stay,advance = after[start]
    observed = sum(x.earned for x in timeline)
    budget = 4*sum(o.slots*w for o,w in zip(offers,scale,strict=True))
    if (len(timeline) != len(offers) or not 0 <= low <= high <= best <= budget or
            max(stay,advance) > best or
            observed+sum(sum(x.path_costs) for x in timeline) != best):
        raise ArithmeticError("Path attribution failed")
    return PathAudit(scale,budget,observed,stay,advance,best,low,high,tuple(reversed(timeline)))
