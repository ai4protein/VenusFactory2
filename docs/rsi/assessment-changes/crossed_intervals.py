"""Paired crossed resampling of writing blocks and publication months."""
from fractions import Fraction
import math

import numpy as np

from editions import need
from estimands import targets,sensitive
from monthly import MONTHS, WRITERS, FEWER

DRAWS = 50_000
UNIT = 1_000_000
CHUNK = 1250
N = WRITERS
L = MONTHS


def matrix(data,rows):
    months = [data[str(i)] for i in range(L)]
    sizes = np.array([part["fixed"]["n"] for part in months],dtype=np.int64)
    need(sizes.shape == (L,) and sizes.sum() == 230 and np.all(sizes > 0))
    values = np.array([[[row.numerator(part,b) for row in rows] for part in months]
                       for b in range(N)],dtype=np.int64)
    need(values.shape == (N,L,len(rows)))
    need(int(np.abs(values).max())*N*L < 2**53)
    return sizes,values


def counts(indices, n):
    """One count vector per draw."""
    labels = (np.arange(len(indices),dtype=np.int64)[:,None]*n+indices).ravel()
    return np.bincount(labels,minlength=len(indices)*n).reshape(len(indices),n)


def plans(draws, circular):
    rng = np.random.Generator(np.random.PCG64(331702 if circular else 331701))
    blocks = rng.integers(0,N,size=(draws,N),dtype=np.int64)
    if circular:
        starts = rng.integers(0,L,size=(draws,8),dtype=np.int64)
        periods = ((starts[:,:,None]+np.arange(3))%L).reshape(draws,-1)[:,:L]
    else:
        periods = rng.integers(0,L,size=(draws,L),dtype=np.int64)
    return counts(blocks,N),counts(periods,L)


def resample(values,sizes,divisors,*,draws,circular):
    writers,periods = plans(draws,circular)
    raw = np.ascontiguousarray(values.reshape(N*L,-1),dtype=np.float64)
    # All terms entering the matrix product are integers and their sums fit
    # in the 53-bit significand. Only the final per-manuscript ratio rounds.
    need(float(np.max(np.abs(raw)))*N*L < 2**53)
    data = np.empty((draws,len(divisors)),dtype=np.float64)
    totals = N*(periods@sizes)
    need(np.all(totals > 0))
    for j in range(0,draws,CHUNK):
        sl = slice(j,j+CHUNK)
        w = writers[sl,:,None]*periods[sl,None,:]
        numer = w.reshape(len(w),N*L).astype(np.float64)@raw
        data[sl] = numer/(totals[sl,None]*divisors[None,:]*UNIT)
    need(np.all(np.isfinite(data)))
    return data


def interval(draws,percent):
    lower = 0.0125 if percent == 97.5 else 0.025
    need(percent in (95,97.5))
    return [float(x) for x in np.quantile(draws,[lower,1-lower],method="linear")]


def interpret(row,estimate,bounds):
    lo,hi = bounds
    margin = Fraction(2,1000)
    if row.test == "margin":
        return bool(estimate >= margin and lo > 0)
    if row.test == "preserve":
        return bool(lo > -0.002)
    if row.test == "positive":
        return bool(lo > 0)
    if row.test == "difference":
        return bool(abs(estimate) >= margin and (lo > 0 or hi < 0))
    need(row.test == "describe")
    return None


def contrast(row,values,sizes,boot):
    weights = row.divisor*UNIT
    denominator = int(sizes.sum())*N*weights
    numerator = int(values.sum())
    exact = Fraction(numerator,denominator)
    percent = 97.5 if row.test == "difference" else 95
    bounds = interval(boot,percent)
    npos = int((values.sum(axis=1)>0).sum())
    return dict(family=row.family,test=row.test,point=float(exact),numerator=numerator,
                denominator=denominator,confidence=percent,interval=bounds,
                positive_blocks=npos,passed=interpret(row,exact,bounds))


def omission(row,values,sizes,reduced,circular):
    n = int(sizes.sum())
    divisor = row.divisor*UNIT
    full = int(values.sum())
    each_block = (full-values.sum(axis=1))/((N-1)*n*divisor)
    each_month = (full-values.sum(axis=0))/(N*(n-sizes)*divisor)
    fewer = reduced["fixed"]["n"]
    new = sum(row.numerator(reduced,i) for i in range(N))
    need(fewer > 0 or new == 0)
    return dict(blocks=each_block.tolist(),months=each_month.tolist(),retained=fewer,
                subset=new/(divisor*N*fewer) if fewer else None,
                circular=interval(circular,97.5 if row.test == "difference" else 95))


def evaluate(data,*,draws=DRAWS):
    rows = targets()
    sizes,values = matrix(data,rows)
    divisors = np.array([c.divisor for c in rows],dtype=np.int64)
    boot = resample(values,sizes,divisors,draws=draws,circular=False)
    main = {row.name:contrast(row,values[:,:,j],sizes,boot[:,j]) for j,row in enumerate(rows)}
    del boot
    chosen = [j for j,row in enumerate(rows) if sensitive(row)]
    aux = resample(values[:,:,chosen],sizes,divisors[chosen],draws=draws,circular=True)
    checks = {rows[j].name:omission(rows[j],values[:,:,j],sizes,data[FEWER],aux[:,t])
              for t,j in enumerate(chosen)}
    need(math.isclose(main["J.G5-G3"]["point"],
                      sum(main["J.G5-G3."+m]["point"] for m in ("credit","choice")),
                      rel_tol=0,abs_tol=1e-13))
    return main,checks
