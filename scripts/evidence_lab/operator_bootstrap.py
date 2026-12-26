"""Paired trajectory contrasts on an exact integer scale."""
from __future__ import annotations

from hashlib import sha256
from operator import itemgetter
from random import Random


CHANGES = ((1,2),(2,3),(3,4),(4,5),(1,5))
GAINS = tuple(f"gain_{a}_{b}" for a,b in CHANGES)
ALIGNMENT = tuple(f"alignment_{a}_{b}" for a,b in CHANGES)
DECISIONS = ("always_accept","fixed_gate","without_reversal")
PATHS = tuple(map(str,range(1,13)))
DRAWS = 24000
SEED = 852013
DENOMINATOR = 1840


def check(ok,msg):
    if not ok:
        raise ValueError(msg)


def contrasts(levels, without=None):
    """Recover the raw numerators from the saved trajectory means."""
    unit=16000 if without is None else 288000
    n=len(levels["aligned"]["1"][1])
    check(50<=n<=320,"Incorrect column count")
    def units(values):
        check(len(values)==n and all(0<=v<=100 and abs(round(v*unit)-v*unit)<1e-6 for v in values),
              "Non-integral group loss")
        return [round(v*unit) for v in values]
    def difference(first,second):
        return [a-b for a,b in zip(first,second,strict=True)]

    out={k:[] for k in (*GAINS,*ALIGNMENT)}
    if without is not None:
        check(len(without)==12 and all(len(r)==n and all(type(x) is int for x in r) for r in without),
              "Unpaired reversal")
        out.update({k:[] for k in DECISIONS})
    for i,p in enumerate(PATHS):
        normal=[units(x) for x in levels["aligned"][p]]
        shuffled=[units(x) for x in levels["shuffled"][p]]
        check(len(normal)==len(shuffled)==6 and normal[0]==shuffled[0],"Invalid common start")
        gap=[difference(u,v) for u,v in zip(shuffled,normal,strict=True)]
        for j,(a,b) in enumerate(CHANGES):
            out[GAINS[j]].append(difference(normal[a],normal[b]))
            out[ALIGNMENT[j]].append(difference(gap[b],gap[a]))
        if without is not None:
            out["always_accept"].append(difference(units(levels["all"][p][5]),normal[5]))
            out["fixed_gate"].append(difference(units(levels["empty"][p][5]),normal[5]))
            out["without_reversal"].append(without[i])
    return out,unit


def quantile(totals, numerator, divisor):
    index,rest=divmod((len(totals)-1)*numerator,DENOMINATOR)
    a=totals[index]
    b=totals[index+1] if rest else a
    return (a*(DENOMINATOR-rest)+b*rest)/(DENOMINATOR*divisor)


def bootstrap(columns,unit,draws=DRAWS):
    """Use independent integer lanes to add all contrasts for the same draw."""
    matrices=list(columns.values())
    n=len(matrices[0][0])
    check(unit in (16000,288000) and len(matrices) in (10,13) and 50<=n<=320 and draws>1,
          "Invalid resampling plan")
    # Each contrast is in [-200,200] pp. Shifting the cells to nonnegative
    # integers makes addition exact with no carry between adjacent lanes.
    offset=200*unit
    bits=48
    mask=(1<<bits)-1
    check(12*n*2*offset<=mask,"Lane overflow")
    packed=[[0]*n for _ in PATHS]
    for matrix in reversed(matrices):
        check(len(matrix)==12,"Path count")
        for dst,row in zip(packed,matrix,strict=True):
            check(len(row)==n,"Column count")
            for j,v in enumerate(row):
                check(type(v) is int and -offset<=v<=offset,"Invalid contrast")
                dst[j]=(dst[j]<<bits)+(v+offset)
    cells=tuple(zip(*packed,strict=True))
    totals=[[] for _ in matrices]
    rng=Random(SEED)
    for _ in range(draws):
        choose=itemgetter(*(rng.randrange(12) for _ in PATHS))
        raw=sum(sum(choose(cells[rng.randrange(n)])) for _ in range(n))
        for values in totals:
            values.append((raw&mask)-12*n*offset)
            raw>>=bits
        check(raw==0,"Unexpected lane")
    stats={}
    divisor=unit*12*n
    for name,matrix,values in zip(columns,matrices,totals,strict=True):
        fingerprint=sha256("".join(f"{x}\n" for x in values).encode("ascii")).hexdigest()
        ordered=sorted(values)
        limits=[quantile(ordered,k,divisor) for k in (1,DENOMINATOR-1)]
        stats[name]=dict(pp=sum(map(sum,matrix))/divisor,adjusted=limits,
                         positive=sum(v>0 for v in values),zero=values.count(0),
                         negative=sum(v<0 for v in values),draw_sha256=fingerprint)
    return stats


def decisions(stats):
    families=dict(gains=GAINS,alignment=ALIGNMENT)
    if len(stats)==13:
        families["decisions"]=DECISIONS
    check(set(stats)=={k for group in families.values() for k in group},"Incomplete family")
    return {key:all(0<stats[k]["adjusted"][0]<stats[k]["adjusted"][1] for k in labels)
            for key,labels in families.items()}
