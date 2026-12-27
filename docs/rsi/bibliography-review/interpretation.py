"""Descriptive influence and calibration checks on frozen submissions only."""
from collections import Counter
from itertools import product,combinations
import math

import checkpoints as cp
import learning as l
import writing as w
from tally import need, digest


def concentrate(index,earlier=frozenset()):
    counts = Counter(i for items in index for i in set(items))
    size = sum(counts.values())
    if not size:
        return dict(items=0,links=0,repeated=None,maximum=None,concentration=None,
                    prior=None),None
    most = min(counts,key=lambda i:(-counts[i],digest(str(i).encode("ascii"))))
    return dict(items=len(counts),links=size,repeated=sum(v for v in counts.values() if v>1)/size,
                maximum=counts[most]/size,concentration=sum(v*v for v in counts.values())/(size*size),
                prior=sum(counts[k] for k in counts if k in earlier)/size),most


def margins(rows,paths,line_ids=w.LINES,kind="submitted"):
    # Binary indicators in the order ranking, update, review.
    levels = ["".join(k) for k in product("01",repeat=3)]
    result = []
    for g,arm in product(cp.CHECKPOINTS[1:],w.ARMS):
        selected = [row for row in rows if row["line"] in line_ids and row["kind"]==kind
                    and row["generation"]==g and row["arm"]==arm]
        need(len(selected)==len(line_ids),"factorial coverage")
        scores = {b:cp.average([cp.moments(paths[p["factors"][b]])["realized"] for p in selected])
                  for b in levels}
        effects = {}
        for b in levels[1:]:
            bits = [j for j,c in enumerate(b) if c=="1"]
            value = 0.
            for size in range(len(bits)+1):
                for subset in combinations(bits,size):
                    tag = "".join("1" if j in subset else "0" for j in range(3))
                    value += (-1)**(len(bits)-size)*scores[tag]
            effects[b] = value
        need(math.isclose(scores["000"]+sum(effects.values()),scores["111"],abs_tol=1e-10),
             "factorial reconstruction")
        result.append(dict(generation=g,arm=arm,cells=scores,effects=effects))
    return result


def leave_block(row,index):
    data = dict(row)
    common,gate = row["common"],row["gate"]
    series = common["gains"]

    def without(items,scale):
        need(0<=index<len(items) and len(items)==len(series),"window size")
        return math.fsum(items[:index]+items[index+1:])/((len(items)-1)*scale)

    data["common"] = dict(common,mean=without(series,l.UNIT))
    data["gate"] = {k:dict(v,payoff=[without(v["blocks"],1)]) for k,v in gate.items()}
    # Only U, C, A and D are read from this object.
    return data


def influence(rows,kind):
    full = cp.contrasts(cp.profile(rows,kind))
    n = len(rows[0]["common"]["gains"])
    remove_block = [cp.contrasts(cp.profile([leave_block(r,j) for r in rows],kind)) for j in range(n)]
    remove_line = [cp.contrasts(cp.profile(rows,kind,lines=[i for i in w.LINES if i!=j])) for j in w.LINES]

    def limits(k,group):
        a = [r[k] for r in group]
        val = full[k]
        sign = lambda x:int(x>1e-12)-int(x< -1e-12)
        return dict(low=min(a),high=max(a),largest=max(abs(x-val) for x in a),
                    unstable=any(sign(x)!=sign(val) for x in a))

    return {k:dict(value=v,block=limits(k,remove_block),line=limits(k,remove_line))
            for k,v in full.items()}


def analyze(result,kind):
    rows = result["rows"]
    bad = {r["line"] for r in rows if not r["valid"]}
    valid = [i for i in w.LINES if i not in bad]
    profile = cp.profile(rows,kind)
    criteria = cp.contrasts(profile)
    return dict(profile=profile,contrasts=criteria,positive=sum(x>1e-12 for x in criteria.values()),
                influence=influence(rows,kind),complete_lines=valid,
                complete=cp.profile(rows,kind,lines=valid) if valid else None,
                lines=[cp.profile(rows,kind,lines=[i]) for i in w.LINES],
                alternate_start=cp.profile(rows,kind,update="line_start"),
                no_donor=cp.profile(rows,kind,gate="reduced"),
                single=cp.profile(rows,kind,gate="initial"),
                factorial=margins(rows,result["paths"],kind=kind))
