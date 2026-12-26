"""Matched, two-way bootstrap summaries for predeclared lineage contrasts."""
from hashlib import sha256
from math import sqrt
from operator import itemgetter
from random import Random
from statistics import variance

RANK = 1440000
SUPERVISOR = RANK * 4 * 176
DRAWS = 24000
TAIL = 3360
SEED = 852013


def validate(columns, unit, draws):
    if type(unit) is not int or unit not in (RANK,SUPERVISOR):
        raise ValueError("Unknown scale")
    k,lo,hi = (31,60,100) if unit==RANK else (11,10,16)
    if (type(columns) is not dict or len(columns)!=k or
            type(draws) is not int or draws<2):
        raise ValueError("Wrong number of contrasts or draws")
    n = None
    for matrix in columns.values():
        if len(matrix)!=12:
            raise ValueError("Missing paired trajectory")
        for row in matrix:
            if n is None:
                n = len(row)
            if (len(row)!=n or not lo<=n<=hi or
                    any(type(v) is not int or abs(v)>unit*200 for v in row)):
                raise ValueError("Bad group allocation or units")
    return n


def marginal(matrix, unit, n):
    paths = list(map(sum,matrix))
    groups = list(map(sum,zip(*matrix,strict=True)))
    def deletion(x):
        size = (len(x)-1)*(12*n//len(x))
        return [(sum(x)-v)/(unit*size) for v in (max(x),min(x))]
    return dict(se_path=sqrt(variance(paths)/12)/(unit*n),
                se_group=sqrt(variance(groups)/n)/(unit*12),
                path_deletion=deletion(paths), group_deletion=deletion(groups),
                improved=sum(x>0 for x in paths), tied=paths.count(0),
                worse=sum(x<0 for x in paths))


def summarize(columns,unit,draws=DRAWS):
    n = validate(columns,unit,draws)
    offset=unit*200
    # Pack a column of contrast values into disjoint non-negative integer
    # fields. Choose width from the largest possible sum in one draw.
    width=(2*offset*n*12).bit_length()
    mask=(1<<width)-1
    by_group=[[0]*12 for _ in range(n)]
    for matrix in reversed(list(columns.values())):
        for i,row in enumerate(matrix):
            for j,value in enumerate(row):
                by_group[j][i]=(by_group[j][i]<<width)+(value+offset)
    rng=Random(SEED)
    totals={k:[] for k in columns}
    for _ in range(draws):
        path=itemgetter(*(rng.randrange(12) for _ in range(12)))
        raw=sum(sum(path(by_group[rng.randrange(n)])) for _ in range(n))
        for values in totals.values():
            values.append((raw & mask)-12*n*offset)
            raw >>= width
        if raw:
            raise ArithmeticError("Draw overflow")
    scale=unit*12*n
    def limit(ordered,t):
        lo,rem=divmod((draws-1)*t,TAIL)
        return (ordered[lo]*TAIL + rem*(ordered[lo+1]-ordered[lo]))/(scale*TAIL)
    result={}
    for name,values in totals.items():
        matrix=columns[name]
        ordered=sorted(values)
        limits=[limit(ordered,k) for k in (1,TAIL-1)]
        threshold=0.01 if name in PRACTICAL else 0
        result[name]=dict(pp=sum(map(sum,matrix))/scale,adjusted=limits,
                          positive=sum(v>0 for v in values),negative=sum(v<0 for v in values),
                          zero=values.count(0),draw_sha256=sha256(
                              "".join(f"{v}\n" for v in values).encode("ascii")).hexdigest(),
                          threshold=threshold, passes=limits[1]>limits[0]>threshold,
                          **marginal(matrix,unit,n))
    return result


PRACTICAL={"credit_1_5","vs_g3","vs_blind","vs_mixed","vs_fixed","vs_leader","vs_uniform",
           "vs_history","vs_first","vs_local"}
