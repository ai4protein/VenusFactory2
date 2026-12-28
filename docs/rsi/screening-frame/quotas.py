"""Post hoc sensitivity over all equal journal quotas."""
from fractions import Fraction
from math import comb
import sys

from capacity import capacity, load
from supplement import HERE, digest, need, pack, save


def sensitivity(n, k):
    need(type(n) is int and n>=0 and type(k) is int and k>0)
    if k>50:
        return None
    tail = sum(comb(n, j)*k**j*(50-k)**(n-j) for j in range(min(8, n+1)))
    scale = 50**n
    probability = Fraction(scale-tail, scale)
    counts = [1]+[0]*8
    for _ in range(n):
        counts = [(50-k)*counts[0]] + [
            k*counts[j-1]+(50-k)*counts[j] for j in range(1, 8)
        ] + [50*counts[8]+k*counts[7]]
    need(counts[-1] == scale-tail and sum(counts)==scale)
    bound = min(Fraction(n*k,400),Fraction(1))
    need(probability<=bound)
    return dict(power=float(probability), markov=float(bound),
                reaches=probability>=Fraction(4,5))


def slots(series):
    # Independent check of the two types of quota. Split after every
    # possible middle window, then maximize the poorest of the three.
    sizes = [n for y,n in series]
    prefix = [0]
    for size in sizes:
        prefix.append(prefix[-1]+size)
    third = max((min(prefix[a],prefix[b]-prefix[a],prefix[-1]-prefix[b])
                 for b in range(2,len(sizes)) for a in range(1,b)),default=0)
    need(third*3 == capacity(series))
    return sum(sizes)//24, third//8


def envelope(journals):
    capacities = [slots(row) for row in journals]
    maximum = max((a for a,b in capacities),default=0)
    result = {}
    for tag, index in (("regular",0),("strict",1)):
        limits = [t[index] for t in capacities]
        rows = []
        for k in range(1, maximum+1):
            n = sum(v>=k for v in limits)
            if n:
                rows.append(dict(k=k, journals=n, episodes=k*n,
                                 eight_possible=n>=8, scenario=sensitivity(n, k)))
        result[tag] = rows
    return result


def main(create):
    primary = load("resolution.json")
    results = envelope(load("groups.json")["evaluation"])
    for tag, table in results.items():
        for key, plan in primary.items():
            row = table[int(key)//24-1]
            need(row["journals"]==plan["units"][tag])
            need(row["scenario"]["power"]==plan["power"][tag])
        candidates = [r for r in table if r["scenario"] is not None]
        print(tag, "maximum K", table[-1]["k"], "maximum K at eight units",
              max((r["k"] for r in table if r["eight_possible"]),default=0))
        print("most episodes",max(table,key=lambda r:r["episodes"]))
        print("largest probability",max(candidates,key=lambda r:r["scenario"]["power"]))
    if create:
        save(HERE/"quotas.json",results)
    need((HERE/"quotas.json").read_bytes()==pack(results))
    print(digest(pack(results)))


if __name__=="__main__":
    need(sys.argv[1:] in ([],["--create"]))
    main(bool(sys.argv[1:]))
