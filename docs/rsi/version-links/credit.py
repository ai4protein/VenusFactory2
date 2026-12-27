"""Exact assignment sensitivity of the existing decision learner on public offers."""
from collections import Counter, defaultdict
from dataclasses import replace
from fractions import Fraction as Q
from itertools import permutations
import json
from math import factorial, prod
import sys

from reader import BASE, digest, require, save

sys.path.insert(0, str(BASE.parent/"supervisor"))
from learning import State

MODES = ("pair","entry","terminal","direct")
ARMS = ("inherit","sham","restart")
LEDGER = BASE.parent/"action-credit"/"ledger.json"
REFERENCE = BASE.parent/"supervisor"/"results.json"
OLD_HASH = "b0eb06f63a387772258c2aa5b542c2d994ef3c187b406d081a862d7c5202b97c"


def allocation(mask):
    """All donor permutations. Missing slots are always fixed."""
    delivered = [i for i,ok in enumerate(mask) if ok]
    for order in permutations(delivered):
        donor = list(range(len(mask)))
        for i,j in zip(delivered,order,strict=True):
            donor[i]=j
        yield tuple(donor)


def trial(state, wave):
    signals = tuple(x[:2] if x else None for x in wave)
    b = tuple(x[2] if x else None for x in wave)
    return state.begin(signals).trial(b)


def advance(vote, c, donor, mode, anchor):
    """Apply a permutation only after the factual choices have been recorded."""
    require(mode in MODES,"intervention")
    b = vote.values
    require(tuple(sorted(donor))==tuple(range(len(b))) and
            all((b[i] is None)==(b[j] is None) for i,j in enumerate(donor)),"invalid permutation")
    swapped = tuple(c[j] for j in donor)
    if mode=="pair":
        return vote.entry.trial(tuple(b[j] for j in donor)).finish(swapped)
    original = vote.finish(c)
    if mode=="entry":
        values = defaultdict(list)
        for i,j in enumerate(donor):
            mean = vote.entry.means[i]
            if mean is not None:
                value = (b[j]+(c[j] if vote.forced[j] else 0))/2
                values[mean>0].append(value)
        groups = tuple((k,sum(v)/len(v)) for k,v in sorted(values.items()))
        new = replace(original.history[-1], entry=groups)
    else:
        # Anchor all admission evidence in the direct intervention only.
        source = anchor if mode=="direct" else original
        new = replace(source.history[-1], keep=vote.finish(swapped).history[-1].keep)
    return State("joint",original.history[:-1]+(new,))


def code(vote):
    return ("".join(x or "-" for x in vote.actions),
            "".join("-" if v is None else str(int(v)) for v in vote.forced))


def returns(waves, actions):
    pay = []
    for row,a in zip((x for wave in waves for x in wave),actions,strict=True):
        if row is None:
            require(a=="-","decision on failure")
            pay.append(Q())
        else:
            b,c = row[2:]
            pay.append({"A":(b+c)/2,"W":b/2,"R":Q()}[a])
    return pay[4:]


def linked(waves):
    state = State("joint")
    actual, forced, anchors = "", "", []
    for wave in waves:
        vote = trial(state,wave)
        a,k = code(vote)
        actual, forced = actual+a, forced+k
        state = vote.finish(tuple(x[3] if x else None for x in wave))
        anchors.append(state)
    return actual,forced,anchors


def distribution(waves, mode, anchors):
    # Exact multiplicities survive when assignments have identical consequences.
    frontier = Counter({(State("joint"),"",""):1})
    factors = []
    for g,wave in enumerate(waves):
        exists = [x is not None for x in wave]
        final = (g==len(waves)-1)
        draws = tuple(allocation(exists)) if not final else (None,)
        factors.append(1 if final else factorial(sum(exists)))
        c = tuple(x[3] if x else None for x in wave)
        expanded = Counter()
        for (state,actions,forced),weight in frontier.items():
            vote = trial(state,wave)
            a,k = code(vote)
            for donor in draws:
                updated = None if final else advance(vote,c,donor,mode,anchors[g])
                expanded[updated, actions+a, forced+k] += weight
        require(sum(expanded.values())==prod(factors),"allocation count")
        frontier = expanded
    table = []
    for (_,a,f),count in sorted(frontier.items()):
        gain = sum(returns(waves,a))/16
        table.append(dict(actions=a,forced=f,count=count,mean=str(gain)))
    return factors, table


def contrast(waves, a, k, factors, traces):
    """Expected gains and absolute changes on original payoffs, by scheduled slot."""
    n = prod(factors)
    base = returns(waves,a)
    s = sum(base)/16
    require(any(t["actions"]==a and t["forced"]==k for t in traces),"identity missing")
    sums = [Q()]*16
    movement = [Q()]*16
    counts = {key:[0]*16 for key in ("entry","forced","action","payoff","withdrawal")}
    lt,eq = 0,0
    distribution = Counter()
    for row in traces:
        p,q,w = row["actions"],row["forced"],row["count"]
        require((a[:4],k[:4])==(p[:4],q[:4]),"G1 changed")
        pay = returns(waves,p)
        diff = sum(pay)/16
        distribution[diff] += w
        lt += w*(diff<s)
        eq += w*(s==diff)
        for i,(x,y) in enumerate(zip(base,pay,strict=True)):
            j = i+4
            sums[i] += w*(x-y)
            movement[i] += w*abs(x-y)
            counts["entry"][i] += w*((a[j]=="R")!=(p[j]=="R"))
            counts["forced"][i] += w*(k[j]!=q[j])
            counts["action"][i] += w*(a[j]!=p[j])
            counts["payoff"][i] += w*(x!=y)
            counts["withdrawal"][i] += w*({a[j],p[j]}=={"W","A"})
    delta = sum(sums)/(16*n)
    bound = sum(movement)/(16*n)
    require(abs(delta)<=bound and sum(distribution.values())==n and
            delta==s-sum(v*w for v,w in distribution.items())/n,"advantage")
    paths = [sum(sums[i::4])/(4*n) for i in range(4)]
    left = [(4*delta-x)/3 for x in paths]
    return dict(assignments=n, factors=factors, trajectories=len(traces),
                linked=str(s), randomized=str(s-delta), advantage=str(delta),
                mean_absolute=str(bound), worse=lt, tied=eq, better=n-lt-eq,
                payoffs=[(str(v),distribution[v]) for v in sorted(distribution)],
                by_slot=counts, can_change={key:sum(bool(v) for v in values)
                                           for key,values in counts.items()},
                generation=[str(sum(sums[i:i+4])/(4*n)) for i in range(0,16,4)],
                path=list(map(str,paths)), without=list(map(str,left)),
                fragile=bool(delta and any(v*delta<=0 for v in left)),traces=traces)


def load(arm, lines):
    waves = []
    for g in range(5):
        wave = []
        for i in range(4):
            row = lines[f"{i}-{arm}"][g]
            require(row["slot"]==f"g{g+1}-p{i}-"+(arm if g else "common"),"bad slot")
            require((row["submitted"] is None)==(row["audit"] is None),"delivery status")
            wave.append(tuple(map(Q,row["audit"]["periods"])) if row["audit"] else None)
        waves.append(tuple(wave))
    return waves


def run():
    ledger = LEDGER.read_bytes().replace(b"\r\n",b"\n")
    require(digest(ledger)==OLD_HASH,"old ledger changed")
    reference = REFERENCE.read_bytes().replace(b"\r\n",b"\n")
    result = dict(ledger=OLD_HASH, reference=digest(reference), arms={})
    for arm in ARMS:
        out = result["arms"][arm] = {}
        waves = load(arm,json.loads(ledger)["lines"])
        a,k,anchors = linked(waves)
        prior = json.loads(reference)["arms"][arm]["joint"]
        require(a=="".join(r["action"] or "-" for r in prior["rows"]) and
                k=="".join("-" if r["forced"] is None else str(int(r["forced"]))
                           for r in prior["rows"]) and
                sum(returns(waves,a))/16==Q(prior["later"]["mean"]),"linked replay")
        for mode in MODES:
            report = contrast(waves,a,k,*distribution(waves,mode,anchors))
            if mode=="entry":
                require(not report["can_change"]["forced"],"changed continuation control")
            if mode=="direct":
                require(not report["can_change"]["entry"],"changed admission control")
            out[mode] = report
            print(arm,mode,report["assignments"],report["can_change"],
                  round(float(Q(report["advantage"])),8),report["fragile"],flush=True)
    return result


if __name__=="__main__":
    save(BASE/"credit.json",run())
