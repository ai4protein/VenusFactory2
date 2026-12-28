"""Finite sample sensitivity analysis using anonymous journal sizes only."""

from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
import json
from math import comb
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
FRAME = "f9f6d03b76fd99d42de35a5adfdcb7f8c073a0febca2f9d222711b462860301f"
CURVE = "f98ef5b46b5b971600bda6ca7a370277d756e4600cfedc8ae4cf51f91fd1c0fa"
SIZE = F(1, 80)
TARGET = F(4, 5)


def require(condition):
    if not condition:
        raise ValueError("Invalid planning input or inconsistent result")


def read(name, pin):
    raw = (HERE.parent/name).read_bytes()
    require(sha256(raw).hexdigest() == pin)
    return json.loads(raw)


def slots(years):
    """Greedily end each of three stages. Never split a year."""
    require(years and all(type(y) is int and type(c) is int and c > 0 for y, c in years))
    require(all(y < z for (y, _), (z, _) in zip(years, years[1:])))
    limit = sum(c for _, c in years)//24
    for k in range(limit, 0, -1):
        count = stages = 0
        for _, c in years:
            count += c
            if count >= 8*k:
                stages += 1
                count = 0
                if stages == 3:
                    return k
    return 0


def sample():
    rooms = [slots(group) for group in read("groups.json", FRAME)["evaluation"]]
    curve = read("quotas.json", CURVE)["strict"]
    require([r["k"] for r in curve] == list(range(1, max(rooms)+1)))
    require(all(sum(k >= r["k"] for k in rooms) == r["journals"] for r in curve))
    return sorted((k for k in rooms if k), reverse=True)


def enough(ks, single):
    """Exact Poisson-binomial tail. Track only zero to seven successes."""
    require(type(single) is bool)
    counts = [1] + [0]*7
    total = 1
    for k in ks:
        require(type(k) is int and 1 <= k <= (50 if single else 100))
        den, tie = (50, 50-k) if single else (50**k, 49**k)
        counts = [v*tie + (counts[i-1]*(den-tie) if i else 0)
                  for i, v in enumerate(counts)]
        total *= den
    return 1 - F(sum(counts), total)


def dilution(n, harm):
    """Level over a mean-null class admitting independent adverse journals."""
    require(type(n) is int and n > 0 and type(harm) is int and harm in (1, 2))
    ratio = 1 + F(1, 50*harm)
    bound = min(F(1), SIZE * ratio**n)
    necessary = 1
    while SIZE * ratio**necessary < TARGET:
        necessary += 1
    return {"harm": harm, "upper": float(bound), "necessary": necessary}


@lru_cache(maxsize=1500, typed=True)
def boundary(m):
    """Return the smaller sign count at the boundary and the unused mass.

    Units of mass are 1/(80 * 2**m). A null sign vector costs 80.
    A tied central shell has one binomial coefficient instead of two.
    """
    require(type(m) is int and 0 <= m <= 1000)
    budget = 1 << m
    choose = 1
    for j in range(m//2+1):
        sides = 1 if j*2 == m else 2
        cost = 80*sides*choose
        if cost >= budget:
            return j, budget, cost
        budget -= cost
        choose = choose*(m-j)//(j+1)
    raise ArithmeticError("Incomplete sign distribution")


def envelope(n, win, loss):
    """Integer summation of the randomized two-sided conditional ceiling.

    win and loss are probabilities in thousandths. The 160 factor clears
    the boundary denominator after cancelling the binomial coefficient.
    """
    require(all(type(x) is int for x in (n, win, loss)))
    require(0 <= n <= 1000 and min(win, loss) >= 0 and win+loss <= 1000)
    positive = [win**i for i in range(n+1)]
    negative = [loss**i for i in range(n+1)]
    result = 0
    for m in range(n+1):
        j, budget, cost = boundary(m)
        choose, mass = 1, 0
        for i in range(j+1):
            shell = positive[i]*negative[m-i]
            if 2*i != m:
                shell += positive[m-i]*negative[i]
            factor = 160*choose
            if i == j:
                factor, remainder = divmod(factor*budget, cost)
                require(remainder == 0)
            mass += factor*shell
            choose = choose*(m-i)//(i+1)
        result += comb(n, m)*(1000-win-loss)**(n-m)*mass
    return F(result, 160*1000**n)


def evaluate(rooms):
    n, total = len(rooms), sum(rooms)
    require(n and 50 <= max(rooms) <= 100)
    caps = []
    for cap in range(1, 51):
        counts = [min(k, cap) for k in rooms]
        once, independent = (enough(counts, flag) for flag in (True, False))
        caps.append(dict(cap=cap, total=sum(counts), once=float(once),
                         independent=float(independent),
                         meets_once=once >= TARGET, meets_independent=independent >= TARGET))
    ceilings = []
    for loss in (0, 1, 5, 10, 20, 50):
        power = envelope(total, loss+20, loss)
        ceilings.append(dict(loss=loss/1000, win=(loss+20)/1000,
                             upper=float(power), sufficient_not_excluded=power >= TARGET))
    return dict(journals=n, total=total, sizes={str(k): v for k, v in Counter(rooms).items()},
                four_largest=sum(sorted(rooms)[-4:]),
                effective_episodes=float(n*n/sum(F(1, k) for k in rooms)),
                effective_journals=float(F(total**2, sum(k*k for k in rooms))),
                caps=caps, all_independent=float(enough(rooms, False)),
                dilution=[dilution(n, h) for h in (1, 2)], ceilings=ceilings)


def main(create):
    data = evaluate(sample())
    raw = json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    path = HERE/"sensitivity.json"
    if create:
        with path.open("xb") as f:
            f.write(raw)
    require(path.read_bytes() == raw)
    print({k:v for k,v in data.items() if k not in ("sizes", "caps", "ceilings")})
    for flag in ("meets_once", "meets_independent"):
        print("First", flag, next((r for r in data["caps"] if r[flag]), None))
    for r in data["ceilings"]:
        print(r)
    print(sha256(raw).hexdigest())


if __name__ == "__main__":
    require(sys.argv[1:] in ([], ["--create"]))
    main(bool(sys.argv[1:]))
