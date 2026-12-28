"""Is an assumed SD possible for a single paired integer count?"""

from fractions import Fraction as Q
from functools import lru_cache
from math import ceil, comb, sqrt
from statistics import NormalDist
import sys

from capacity import load
from supplement import HERE, digest, need, pack, save


EFFECT = Q(1, 50)
TARGET = Q(4, 5)
ALPHA = Q(1, 80)
QUOTAS = (24, 48, 96, 192)
SIGMA = ("0.04", "0.08", "0.12", "0.16")


def required_wins():
    r = 1
    while Q(2, 2**r) > ALPHA:
        r += 1
    return r


@lru_cache(maxsize=256, typed=True)
def sparse(n, k):
    """Exact probability of enough wins in the sparse example."""
    need(type(n) is int and 0 <= n <= 65535)
    need(type(k) is int and k in (1, 2, 4, 8))
    if n < required_wins():
        return Q(0)
    p = k*EFFECT
    a, b = p.numerator, p.denominator
    missed = sum(comb(n, j) * a**j * (b-a)**(n-j) for j in range(required_wins()))
    return 1-Q(missed, b**n)


def first_sufficient(k):
    hi, lo = 1, 0
    while sparse(hi, k) < TARGET:
        lo, hi = hi, hi*2
    while lo+1 < hi:
        mid = (lo+hi)//2
        if sparse(mid, k) < TARGET:
            lo = mid
        else:
            hi = mid
    need(sparse(hi-1, k) < TARGET <= sparse(hi, k))
    return hi


def evaluate(holdout):
    dist = NormalDist()
    multiplier = dist.inv_cdf(float(1-ALPHA/2)) + dist.inv_cdf(float(TARGET))
    out = {}
    for m in QUOTAS:
        k = m//24
        variance = EFFECT/k - EFFECT**2
        sd = sqrt(variance)
        gaussian = ceil((multiplier * sd / float(EFFECT))**2)
        exact = first_sufficient(k)
        size = {a:holdout[a][str(m)]["units"] for a in ("regular","strict")}
        power = {a:float(sparse(n, k)) for a, n in size.items()}
        out[str(m)] = dict(episodes=k, min_sd=sd, variance=str(variance),
                           gaussian=gaussian, needed=exact, units=size, power=power,
                           threshold=[float(sparse(j,k)) for j in (exact-1,exact)],
                           reaches={a:sparse(n,k) >= TARGET for a,n in size.items()},
                           feasible={s:Q(s)**2 >= variance for s in SIGMA})
    return out


def main(create):
    data = evaluate(load("capacity.json")["partitions"]["evaluation"])
    for key, info in data.items():
        print(key, info["units"], info["needed"], info["power"])
    path = HERE/"resolution.json"
    if create:
        save(path, data)
    need(path.read_bytes() == pack(data))
    print(digest(pack(data)))


if __name__ == "__main__":
    need(sys.argv[1:] in ([], ["--create"]))
    main(bool(sys.argv[1:]))
