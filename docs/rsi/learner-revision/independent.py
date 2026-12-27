"""Independent scalar replay of the learner-revision development protocol.

Read only the existing anonymized coefficient table. No generation or scoring
data outside that development set are opened. Print aggregates to stdout only.
"""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from itertools import accumulate, product
import json
from math import lcm
from pathlib import Path
import sys

SRC = Path(__file__).resolve().parents[1] / "venue-editor/development.json"
BILLION = 10**9
PPM = 10**6
ZERO = (0, 0, 0)
SIGNS = "+-0"
KEYS = [a+s for a in "RWA" for s in SIGNS]
order = sorted(range(360), key=lambda i: sha256(f"learn-revision-v1/{i}".encode("ascii")).digest())
groups = [order[i:i+6] for i in range(60, 360, 6)]


def mean(values):
    values = list(values)
    return sum(values, F()) / len(values)


def ratio(l, q):
    return F(max(-4*q, min(4*q, l)), 2*q) if q else F(0)


def features(block):
    pooled = ratio(*(sum(a[i] for row in block[:2] for a in row) for i in (0, 1)))
    out = []
    for (l1, q1), (l2, q2) in zip(*block[:2]):
        d = ratio(l1+l2, q1+q2)
        h = d / (1+abs(ratio(l1, q1)-ratio(l2, q2)))
        out.append((d, pooled if q1+q2 else F(), h))
    return out


def det(matrix):
    a,b,c = matrix
    return sum(a[j]*(b[(j+1)%3]*c[(j+2)%3]-b[(j+2)%3]*c[(j+1)%3]) for j in range(3))


def fit(journals, prior, divisor, rotate=None):
    # Integer-scaled normal equations for the three unknowns in millionths.
    # Every journal has unit weight regardless of its number of blocks.
    v = [[F() for _ in range(4)] for _ in range(3)]
    for g, journal in enumerate(journals):
        pairs = ((block, block) for block in journal)
        weight = F(1, 6*len(journal)*len(journals))
        if rotate is not None:
            donor = journals[(g+rotate) % len(journals)]
            pairs = product(journal, donor)
            weight /= len(donor)
        for block, source in pairs:
            for j, f in enumerate(features(source)):
                lt, qt = (sum(row[j][i] for row in block[2:]) for i in (0, 1))
                for i in range(3):
                    for k in range(3):
                        v[i][k] += weight*qt*f[i]*f[k]
                    v[i][3] += weight*(lt*PPM//2)*f[i]
    lam = BILLION // divisor
    for i in range(3):
        v[i][i] += lam
        v[i][3] += lam*prior[i]
        scale = lcm(*(a.denominator for a in v[i]))
        v[i] = [a.numerator*(scale//a.denominator) for a in v[i]]
    denom = det(v)
    assert denom > 0
    weights = []
    for q in range(3):
        num = det([[r[3] if j==q else r[j] for j in range(3)] for r in v])
        lo, rem = divmod(abs(num), denom)
        rounded = lo + int(2*rem>denom or (2*rem==denom and lo%2==1))
        weights.append((1 if num>=0 else -1)*min(PPM, rounded))
    return tuple(weights)


def correction(block, w):
    return tuple(max(-10000, min(10000, round(sum(k*x for k,x in zip(w, row))/100)))
                 for row in features(block))


def periods(block, z):
    by_half = []
    for coeff in block[2:]:
        u = sum((10000*l - q*d)*d for (l,q),d in zip(coeff, z))
        value = (abs(u)+50_000_000)//100_000_000
        by_half.append(-value if u < 0 else value)
    return tuple(F(by_half[i]+by_half[i+1], 2) for i in (0, 2, 4))


def target(journals, w, prior, rotate=None):
    for index, journal in enumerate(journals):
        pairs = ((block, block) for block in journal)
        if rotate is not None:
            pairs = product(journal, journals[(index+rotate) % len(journals)])
        differences = []
        for block, source in pairs:
            new = periods(block, correction(source, w))
            old = periods(block, correction(source, prior))
            differences.append(tuple(x-y for x,y in zip(new, old)))
        yield tuple(map(mean, zip(*differences)))


def sign(value):
    return "+" if value > 0 else "-" if value < 0 else "0"


def key(obs):
    a,b,c = obs
    return ("R" if a<=0 else "W" if a+b<=0 else "A")+sign(c)


def outcome(obs):
    a,b,c = obs
    value = F() if a<=0 else b/2 if a+b<=0 else (b+c)/2
    return (a, b, c, value, max(F(), b, b+c)/2, (b+c)/2)


def aggregate(trios):
    raw = [x for group in trios for x in group]
    types = Counter(key(v) for v in raw)
    by_group = Counter(k for group in trios for k in set(map(key, group)))
    returns = list(map(outcome, raw))
    u = [mean(z)/100_000 for z in zip(*returns)]
    return {
        "action_sign": {k:types[k] for k in KEYS},
        "distinct_groups": {k:by_group[k] for k in KEYS},
        "sets_sign": [[[sum(sign(v[i])==s for group in trios[t:t+10] for v in group)
                        for s in SIGNS] for i in (0,1,2)] for t in range(0, 50, 10)],
        "bp": dict(zip(("a","b","c","realized","oracle","forced_bc"), map(float,u))),
        "exact": list(map(str,u)),
    }


def process(data, name, detailed):
    blocks = data["statistics"][name]
    ends = list(accumulate(data["blocks"], initial=0))
    assert len(ends)==361 and ends[-1]==len(blocks)==610
    all_journals = [blocks[l:r] for l,r in zip(ends, ends[1:])]
    prior = fit([all_journals[i] for i in order[:60]], ZERO, 1000)
    nround = [0,0]
    for block in blocks:
        for (d,m,h), z in zip(features(block),correction(block,(250000,0,0))):
            nround[0] += round(float(d)*2500)!=z
            nround[1] += round(round(float(d)/4,4)*10000)!=z
    cases = [([all_journals[i] for i in g[:3]], [all_journals[i] for i in g[3:]]) for g in groups]
    counts, main, fitted = [], [], []
    for origin, incoming in cases:
        w = fit(origin, prior, 100)
        fitted.append(w)
        counts.append(len({correction(j[0], w) for j in incoming}))
        main.append(list(target(incoming, w, prior)))
    pooled = [[tuple(map(mean, zip(*group)))] for group in main]
    summary = dict(predictor=name, reference_ppm=prior, float_quarter_differences=nround,
                   distinct_per_group=counts, distinct_weights=len(set(fitted)),
                   main=aggregate(main), pooled_alternative=aggregate(pooled))
    if detailed:
        summary["group_details"] = [dict(index=i, revision_ppm=w, distinct=k,
                                         outcomes=[[key(row), *map(str, row)] for row in group])
                                    for i,(w,k,group) in enumerate(zip(fitted,counts,main))]
        controls = {}
        for mode in ("source","target"):
            for rotate in range(3):
                values = []
                for (origin, incoming), w in zip(cases,fitted):
                    if mode == "source":
                        w = fit(origin, prior, 100, rotate)
                    values.append(list(target(incoming,w,prior,rotate if mode=="target" else None)))
                controls[f"{mode}{rotate}"] = aggregate(values)["bp"]
        for denom in (1000,10):
            values = [list(target(incoming,fit(origin,prior,denom),prior)) for origin,incoming in cases]
            controls[f"inv_lambda_{denom}"] = aggregate(values)["bp"]
        for k,w in (("quarter_local",(250000,0,0)),("quarter_pooled",(0,250000,0)),("unedited",ZERO)):
            controls[k] = aggregate([list(target(incoming,w,prior)) for _,incoming in cases])["bp"]
        summary["controls"] = controls
    return summary


if __name__ == "__main__":
    raw = SRC.read_bytes()
    for predictor in ("adjusted","title"):
        print(json.dumps(process(json.loads(raw), predictor, "--detail" in sys.argv[1:])),flush=True)
