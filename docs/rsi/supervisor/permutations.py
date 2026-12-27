"""Exhaustive intervention on terminal feedback, holding proposals and payoffs fixed."""
from collections import Counter
from fractions import Fraction as Q
from itertools import permutations, product
import json
from math import factorial, prod

from learning import State
from replay import ARMS, HERE, LEDGER, digest, require


def allocations(signals, terminal):
    strata = [[i for i,v in enumerate(signals) if v is not None and (sum(v)>0) == side]
              for side in (False, True)]
    counts = Counter()
    for source in product(*(permutations(group) for group in strata)):
        out = list(terminal)
        for group, donors in zip(strata, source, strict=True):
            for i,j in zip(group, donors, strict=True):
                out[i] = terminal[j]
        counts[tuple(out)] += 1
    require(sum(counts.values()) == prod(factorial(len(s)) for s in strata), "allocation count")
    return counts


def encode(actions, forced):
    return ("".join(a or "-" for a in actions),
            "".join("-" if b is None else str(int(b)) for b in forced))


def trace(rows):
    return encode([r["action"] for r in rows], [r["forced"] for r in rows])


def explore(offers):
    # Coalesce numerically identical histories and votes, preserving multiplicity.
    frontier = Counter({(State("joint"),"",""):1})
    sizes, payoffs = [], []
    for g, wave in enumerate(offers, 1):
        def column(k):
            return tuple(x[k] if x is not None else None for x in wave)
        signals = tuple(x[:2] if x is not None else None for x in wave)
        b,c = column(2),column(3)
        if g > 1:
            for x in wave:
                payoffs.append({"-":Q()} if x is None else
                               {"R":Q(), "W":x[2]/2, "A":(x[2]+x[3])/2})
        draws = allocations(signals,c) if g < 5 else Counter({c:1})
        sizes.append(sum(draws.values()))
        expanded = Counter()
        for (state, old_actions, old_forced), count in frontier.items():
            trial = state.begin(signals).trial(b)
            a,f = encode(trial.actions,trial.forced)
            for feedback, n in draws.items():
                child = trial.finish(feedback) if g < 5 else None
                expanded[child, old_actions+a, old_forced+f] += count*n
        frontier = expanded
        require(sum(frontier.values()) == prod(sizes), "lost multiplicity")
    traces = []
    for (_,actions,forced), count in sorted(frontier.items()):
        mean = sum(p[x] for p,x in zip(payoffs, actions[4:],strict=True))/16
        traces.append(dict(actions=actions, forced=forced, count=count, mean=str(mean)))
    return sizes[:-1], traces


def report(offers, arm):
    sizes, traces = explore(offers)
    a, f = trace(arm["joint"]["rows"])
    mean = Q(arm["joint"]["later"]["mean"])
    for name in ("joint","rotated"):
        check = trace(arm[name]["rows"])
        require(any((t["actions"],t["forced"]) == check and
                    t["mean"] == arm[name]["later"]["mean"] for t in traces), name+" not found")
    counts = Counter()
    number = prod(sizes)
    for row in traces:
        counts[Q(row["mean"])] += row["count"]
    require(sum(counts.values()) == number, "distribution")

    def changes(field, original, test):
        changed = [sum(t["count"] for t in traces if test(t[field][i]) != test(ref))
                   for i,ref in enumerate(original)]
        identical = sum(t["count"] for t in traces if all(
            test(x)==test(y) for x,y in zip(t[field],original,strict=True)))
        return dict(identical=identical, fraction=str(Q(identical,number)),
                    changes=[changed[i:i+4] for i in range(0,20,4)])

    return dict(multiplicities=sizes, assignments=number, traces=traces,
                action_sequences=len({t["actions"] for t in traces}),
                actions=changes("actions",a,str), forced=changes("forced",f,str),
                entry=changes("actions",a,lambda x:x in ("A","W")),
                distribution=[dict(value=str(v),count=n) for v,n in sorted(counts.items())],
                average=str(sum(v*n for v,n in counts.items())/number), linked=str(mean),
                below_linked=sum(n for v,n in counts.items() if v < mean),
                tied=counts[mean], above_linked=sum(n for v,n in counts.items() if v > mean))


def run():
    result = json.loads((HERE/"results.json").read_bytes())
    require(digest(LEDGER) == result["ledger"], "ledger differs")
    lines = json.loads(LEDGER.read_bytes())["lines"]
    out = {}
    for arm in ARMS:
        offers = []
        for g in range(5):
            records = [lines[f"{i}-{arm}"][g]["audit"] for i in range(4)]
            offers.append(tuple(tuple(map(Q,x["periods"])) if x else None for x in records))
        out[arm] = report(offers, result["arms"][arm])
    return dict(arms=out, sources={name:digest(HERE/name) for name in
                                  ("results.json","PERMUTATIONS.md","permutations.py","learning.py")})


if __name__ == "__main__":
    result = run()
    blob = (json.dumps(result, sort_keys=True, indent=2)+"\n").encode()
    path = HERE/"permutations.json"
    if not path.exists():
        with path.open("xb") as file:
            file.write(blob)
    require(not path.is_symlink() and path.read_bytes().replace(b"\r\n", b"\n") == blob,
            "changed permutation results")
    for name, data in result["arms"].items():
        print(name, data["multiplicities"], data["assignments"], data["action_sequences"],
              *(data[k]["identical"] for k in ("entry","actions","forced")),
              data["below_linked"],data["tied"],data["above_linked"])
        print([round(float(Q(v)),8) for v in (data["distribution"][0]["value"],
               data["average"],data["distribution"][-1]["value"],data["linked"])])
