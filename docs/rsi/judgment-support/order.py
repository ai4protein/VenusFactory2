"""After-the-fact check of the dependence on the within-triple order."""
from collections import defaultdict
from itertools import permutations
from pathlib import Path
import json
import bridge


def analyze(triples):
    variants = {}
    for idx in permutations(range(3)):
        stats = defaultdict(list)
        for t, by_block in enumerate(triples):
            blocks = [by_block[str(3*t+j)] for j in idx]
            for k in blocks[0]:
                x,y,z = [row[k] for row in blocks]
                a = bridge.action(x,y)
                v = bridge.payoff(a,x,y,z)
                stats[a, bridge.sign(v)].append((t,int(k.split("-")[0]),v))
        counts = {}
        passed = True
        for b in bridge.BRANCHES:
            counts[b] = {}
            for s in [-1,0,1]:
                obs = stats[b,s]
                npath = len({p for _,p,_ in obs})
                nt = len({t for t,_,_ in obs})
                counts[b][str(s)] = dict(n=len(obs),paths=npath,triples=nt)
                if s and (npath<8 or nt<4):
                    passed=False
        variants["".join(str(i+1) for i in idx)] = dict(support=counts,pass_support=passed)
    return variants


if __name__=="__main__":
    data = bridge.payload("bridge.json", "19558f2adb54cfdfd1cb6dd984e3a1c21f6440c19ee9c81d644516d01f69b3c8")
    rows = analyze(data["triples"])
    if rows["123"]["support"] != data["support"]:
        raise ValueError("Original order did not replay")
    print(json.dumps(rows,sort_keys=True,indent=2))
