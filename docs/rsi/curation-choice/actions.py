"""Replay all approval programs with the same screens, never test feedback."""
from fractions import Fraction
from itertools import chain

from brief import ARMS, shown, shuffle
from corpus import need, pack
from episodes import Gate, RAW, LOCAL, audit_gate, features, pairs


def smooth(suffix):
    return ["div",["add",["mul","n","m"+suffix],["mul",6,"g"+suffix]],["add","n",6]]


BASES = {
    "hold":dict(adopt=0,revert=0),
    "adopt":dict(adopt=1,revert=0),
    "revert":dict(adopt=0,revert=1),
    "screen":RAW,
    "global":dict(adopt="ga",revert="gr"),
    "local":dict(adopt="ma",revert="mr"),
    "global_correction":dict(adopt=["add","x","ua"],revert=["add","y","ur"]),
    "local_correction":LOCAL,
    "smooth":dict(adopt=smooth("a"),revert=smooth("r")),
}
ABLATIONS = {
    "conditional_adopt":("ma","ba","ea","fa"),
    "conditional_revert":("mr","br","er","fr"),
    "no_adopt":("ma","ba","ea","fa","ga","ua"),
    "no_revert":("mr","br","er","fr","gr","ur"),
    "no_regret":("ea","fa","er","fr")
}
REPEATS = 32


def mask(program,names):
    def visit(v):
        if type(v) is list:
            return [v[0], *(visit(c) for c in v[1:])]
        return 0 if v in names else v
    return {k:visit(expr) for k,expr in program.items()}


def stacks(policies):
    paths = {}
    for p in policies:
        key = (p["arm"],p["line"])
        need(key not in paths and len(p["invalid"])==len(p["rules"])==5)
        for g,bad in enumerate(p["invalid"]):
            need(type(bad) is bool)
            if bad:
                need(pack(p["rules"][g])==pack(p["rules"][g-1] if g else RAW))
        paths[key] = p["rules"]
    need(set(paths)=={(k,i) for k in ARMS for i in range(3)})
    for i in range(3):
        need(len({pack(paths[k,i][0]) for k in ARMS})==1)
    return paths


def history(waves,arm,line,through):
    return [item for w,rows in enumerate(waves[:through],1)
            for item in shown(rows,arm,w,line)]


def changed(left,right):
    return sum(a!=b for u,v in zip(left,right,strict=True) for a,b in zip(u,v,strict=True))


def apply(screens,program,bank):
    """Every choice is evaluated independently with two implementations."""
    rule = Gate(program)
    result = []
    for s in screens:
        code = rule.choose(s,bank)
        need(code==audit_gate.choice(program,s,bank))
        result.append(str(code))
    return "".join(result)


def baseline(key,s,bank):
    if key in ("hold","adopt","revert"):
        return ("hold","adopt","revert").index(key)
    v = features(s,bank)
    need(v==audit_gate.measures(s,bank))
    def score(q,d):
        if key=="screen":
            return v[d]
        if key=="smooth":
            return (v["n"]*v["m"+q]+6*v["g"+q])/(v["n"]+6)
        if key.endswith("_correction"):
            return v[d]+v[("u" if key.startswith("global") else "b")+q]
        return v[("g" if key=="global" else "m")+q]
    scores = [Fraction(),score("a","x"),score("r","y")]
    return scores.index(max(scores))


def decisions(policies,development,screens):
    paths = stacks(policies)
    waves = list(map(pairs,development))
    warm = list(chain.from_iterable(waves))
    need(len(waves)==4 and all(len(w)==18 for w in waves))
    out, cache = {}, {}
    def cached(rule,bank):
        stamp = pack([rule,bank])
        if stamp not in cache:
            cache[stamp] = apply(screens,rule,bank)
        return cache[stamp]

    for arm in ARMS:
        for g in range(5):
            for kind,bank in (("warm",warm),("cold",[]),("first",waves[0]),("native",None)):
                out[f"{arm}.{g}.{kind}"] = [
                    cached(paths[arm,i][g],bank if bank is not None else history(waves,arm,i,g))
                    for i in range(3)]
    for name,rule in BASES.items():
        row = cached(rule,warm)
        need(row=="".join(str(baseline(name,s,warm)) for s in screens))
        out["base."+name] = [row]*3
    for name,names in ABLATIONS.items():
        out["drop."+name] = [cached(mask(paths["paired",i][4],names),warm) for i in range(3)]
    for k in range(REPEATS):
        scrambled = [item for w,rows in enumerate(waves,1)
                     for item in shuffle(rows,490000+10*k+w)]
        need(sorted(t for _,t in scrambled)==sorted(t for _,t in warm))
        for g in (0,4):
            out[f"shuffle.{g}.{k}"] = [
                cached(paths["paired",i][g],scrambled) for i in range(3)]
    return out
