"""Learning rule, sufficient statistics and independent refits on fresh journals."""
from dataclasses import dataclass
from fractions import Fraction as Q
from hashlib import sha256
import json
from math import lcm
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent/"venue-editor"/"development.json"
HASH = "15902c29ff6e62acd162ae9962d733c7aef658804ebc7fbe7902ff8079342048"
UNIT = 10**9
MICRO = 10**6
ZERO = (0,0,0)
LOCAL = (250000,0,0)
POOLED = (0,250000,0)
INDEX = range(3)


def require(test, message):
    if not test:
        raise ValueError(message)


def digest(raw):
    return sha256(raw).hexdigest()


def read(path):
    return path.read_bytes().replace(b"\r\n",b"\n")


def load():
    raw = read(SOURCE)
    require(digest(raw)==HASH, "development fingerprint")
    data = json.loads(raw)
    counts = data["blocks"]
    require(len(counts)==360 and min(counts)>0 and sum(counts)==610, "sample size")
    return data


def allocate():
    order = sorted(range(360),key=lambda i:digest(f"learn-revision-v1/{i}".encode()))
    groups = [(tuple(order[k:k+3]),tuple(order[k+3:k+6])) for k in range(60,360,6)]
    return tuple(order[:60]), tuple(groups)


def mean(values):
    rows = tuple(values)
    return sum(rows,Q())/len(rows)


def clip(z,limit=1):
    return min(Q(limit),max(Q(-limit),z))


def optimum(pairs):
    x,y = zip(*pairs,strict=True)
    return clip(Q(sum(x),2*sum(y)),2) if sum(y) else Q()


def features(first,second):
    m = optimum(first+second)
    result = []
    for a,b in zip(first,second,strict=True):
        if a[1]+b[1]==0:
            result.append((Q(),)*3)
            continue
        d = optimum((a,b))
        h = d/(1+abs(optimum((a,))-optimum((b,))))
        result.append((d,m,h))
    return tuple(result)


@dataclass(frozen=True)
class Block:
    inputs: tuple
    tests: tuple


def journals(data, predictor):
    rows = data["statistics"][predictor]
    bank = []
    for raw in rows:
        require(len(raw)==8 and all(len(s)==3 and all(len(p)==2 and
                all(type(x) is int and abs(x)<=UNIT for x in p) and p[1]>=0
                for p in s) for s in raw), "invalid block")
        bank.append(Block(features(*raw[:2]),
                          tuple(tuple(tuple(p) for p in period) for period in raw[2:])))
    result = []
    i = 0
    for n in data["blocks"]:
        result.append(tuple(bank[i:i+n]))
        i += n
    require(len(bank)==i, "incomplete journal")
    return tuple(result)


def matched(target,donor=None):
    """Use exact block matches, or pair all recipient blocks with each donor F."""
    if donor is None:
        return tuple((r.inputs,r.tests) for r in target)
    return tuple((f.inputs,r.tests) for f in donor for r in target)


def moments(pairs):
    """Return r/2 followed by row-major H. L and Q are archived in billionths."""
    totals = [Q() for _ in range(12)]
    for inputs, tests in pairs:
        for column, f in enumerate(inputs):
            linear, curvature = zip(*(period[column] for period in tests),strict=True)
            a, b = sum(linear), sum(curvature)
            for i in INDEX:
                totals[i] += f[i]*a
                for j in INDEX:
                    totals[3+3*i+j] += b*f[i]*f[j]
    return tuple(x/((12 if i<3 else 6)*UNIT*len(pairs)) for i,x in enumerate(totals))


def aggregate(bank, keys, shift=None):
    cells = [moments(matched(bank[k], None if shift is None else
                             bank[keys[(i+shift)%len(keys)]])) for i,k in enumerate(keys)]
    return tuple(map(mean,zip(*cells,strict=True)))


def determinant(rows):
    (a,b,c),(d,e,f),(g,h,i) = rows
    return a*(e*i-f*h)-b*(d*i-f*g)+c*(d*h-e*g)


def solve(stat, strength, center):
    require(type(strength) is Q and strength>0 and len(stat)==12 and
            all(type(x) is int and abs(x)<=MICRO for x in center) and len(center)==3,
            "ridge arguments")
    rhs = [stat[i]+strength*center[i]/MICRO for i in INDEX]
    mat = [[stat[3+3*i+j]+strength*(i==j) for j in INDEX] for i in INDEX]
    require(all(mat[i][j]==mat[j][i] for i in INDEX for j in INDEX), "asymmetric moments")
    scale = lcm(*(v.denominator for row in [*mat,rhs] for v in row))
    scaled = [[v.numerator*(scale//v.denominator) for v in row] for row in [*mat,rhs]]
    numer, target = scaled[:3], scaled[3]
    denom = determinant(numer)
    require(denom>0, "nonpositive determinant")
    out = []
    for column in INDEX:
        new = [[target[i] if j==column else numer[i][j] for j in INDEX] for i in INDEX]
        out.append(round(MICRO*clip(Q(determinant(new),denom))))
    return tuple(out)


def refit(w, inputs):
    require(len(w)==3 and len(inputs)==3 and
            all(type(z) is int and abs(z)<=MICRO for z in w), "learner")
    return tuple(round(10000*clip(sum((v*z for v,z in zip(f,w,strict=True)),Q())/MICRO))
                 for f in inputs)


def value(delta, period):
    num = sum(z*(10000*a-z*b) for z,(a,b) in zip(delta,period,strict=True))
    rounded = (abs(num)+50000000)//100000000
    return -rounded if num<0 else rounded


def score(w, pairs):
    """Return unedited minus corrected loss, in Brier basis points."""
    totals = [0]*6
    for inputs, tests in pairs:
        delta = refit(w, inputs)
        for i,period in enumerate(tests):
            totals[i] += value(delta,period)
    return tuple(Q(totals[i]+totals[i+1],2*len(pairs)*100000) for i in (0,2,4))
