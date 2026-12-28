"""Post hoc common-panel evaluation. No changes to the primary run."""
from collections import Counter
from fractions import Fraction as Q
from pathlib import Path
import json
import sys

import experiment as ex
from experiment import HERE, digest, need, pack, Program

PIN = "dd8d9b3291f7a92671c956f3bc1894d6d29d42087aa4d5b04ba4138693936e59"


def inputs():
    frozen = (HERE/"screen.lock").read_bytes()
    need(digest(frozen)==PIN)
    hashes = json.loads(frozen)["outputs"]
    def read(name):
        raw = (HERE/name).read_bytes()
        need(digest(raw)==hashes[name])
        return json.loads(raw)
    meta = read("programs.json")
    rows = [r for b in range(13) for r in read(f"block{b:02}.json")]
    return meta, rows


def grid(meta, blocks):
    values = {}
    for name, code in sorted(meta["bank"].items()):
        item = Program(code)
        need(ex.key(item)==name)
        groups = []
        for group in blocks:
            stages = []
            for rows in group[1::2]:
                result = ex.exact(item, rows)
                need(result==ex.oracle.exact(code,rows))
                stages.append(list(map(str,result)))
            groups.append(stages)
        values[name] = groups
    return values


def pair(raw):
    return tuple(Q(v) for v in raw[:3])


def avg(items):
    items = list(items)
    return tuple(sum(col,Q())/len(items) for col in zip(*items,strict=True))


def diff(x,y):
    return tuple(a-b for a,b in zip(x,y,strict=True))


def stats(rows):
    rows = list(rows)
    x,y,z = avg(rows)
    vals = [sum(v) for v in rows]
    return dict(per_pair=float((x+y+z)/3), first=float(x), check=float(y), terminal=float(z),
                positive=sum(v>0 for v in vals), negative=sum(v<0 for v in vals), n=len(rows))


def bank_bound(meta, values):
    rows = []
    for b in range(13):
        for i in range(4):
            scores = [pair(table[b][i]) for table in values.values()]
            joint = pair(meta["direct"][5][b][i])
            rows.append((max(scores,key=sum),joint))
    return dict(best=stats(a for a,_ in rows), joint=stats(b for _,b in rows),
                difference=stats(diff(a,b) for a,b in rows))


def compare(meta, records, values):
    need(set(meta["bank"]) == set(values))
    for r in records:
        for i, p in enumerate(r["options"]):
            if p is not None:
                need(r["audit"][i]==values[p][r["b"]][r["g"]-1])
    outside = {}
    for p, table in values.items():
        for source in range(13):
            outside[p,source] = avg(pair(v) for k,data in enumerate(table)
                                    if k!=source for v in data)

    live = {(r["b"],r["l"],r["g"],r["arm"]):r for r in records if r["kind"]=="live"}
    need(len(live)==13*3*4*len(ex.LIVE))
    def retained(b, line, g, arm):
        version = meta["donors"][line][0] if not g else live[b,line,g,arm]["after"][-1]
        return outside[version,b]

    paths = [(b,line) for b in range(13) for line in range(3)]
    arms = {}
    for arm in ex.LIVE:
        stages = []
        for g in range(1,5):
            selected = [retained(b,l,g,arm) for b,l in paths]
            prior = [retained(b,l,g-1,arm) for b,l in paths]
            none = [retained(b,l,g,"neither") for b,l in paths]
            root = [retained(b,l,0,arm) for b,l in paths]
            stages.append(dict(score=stats(selected),
                               step=stats(map(diff,selected,prior)),
                               initial=stats(map(diff,selected,root)),
                               versus_none=stats(map(diff,selected,none))))
        arms[arm]=stages

    flags = Counter()
    differences = {}
    def compare_chosen(row, options):
        action = row["choice"]
        best = options[0] if action else max(options[1:] or [options[0]],key=sum)
        return sum(options[action])-sum(best)

    for (b,line,g,arm),r in live.items():
        if arm!="both":
            continue
        role = ("hold","accept","rollback")[r["choice"]]
        alt = [outside[x,b] if x else None for x in r["options"]]
        observed = [pair(x) if x else None for x in r["audit"]]
        # For a hold the best comparison must exclude missing options.
        if not r["choice"]:
            alt = [v for v in alt if v is not None]
            observed = [v for v in observed if v is not None]
        old = compare_chosen(r,observed)
        new = compare_chosen(r,alt)
        need(max(0,-old)==Q(r["gap"]))
        a = "harm" if old<0 else "gain" if old>0 else "tie"
        c = "harm" if new<0 else "gain" if new>0 else "tie"
        flags[role+"."+a+"."+c] += 1
        if g>1:
            ref = live[b,line,g,"neither"]
            for field in ("audit","other"):
                def select(q):
                    if field=="audit":
                        return pair(q[field][q["choice"]])
                    return outside[q["after"][-1],b]
                differences.setdefault(field,[]).append(diff(select(r),select(ref)))
    return dict(arms=arms, bound=bank_bound(meta,values), compared=len(values)*13*4,
                direction=dict(flags), paired={k:stats(x) for k,x in differences.items()})


def main():
    blocks, _ = ex.sources()
    meta, records = inputs()
    values = grid(meta,blocks)
    results = compare(meta,records,values)
    outputs = {"cross.json":pack(results), "values.json":pack(values)}
    if len(sys.argv)==2:
        root = Path(sys.argv[1]).resolve()
        need(ex.SRC.parent not in (root,*root.parents))
        root.mkdir()
        for key, data in outputs.items():
            with (root/key).open("xb") as f:
                f.write(data)
    else:
        need(len(sys.argv)==1 and all((HERE/k).read_bytes()==v for k,v in outputs.items()))
    print(digest(pack({k:digest(v) for k,v in outputs.items()})))


if __name__ == "__main__":
    main()
