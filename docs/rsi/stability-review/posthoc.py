"""Post hoc checks. No action is revised using these outputs."""
from collections import Counter
import json
from pathlib import Path
import sys

from forecast import sources, verified
from access import need, pack, sha
from independent import _row, _evaluate
from pairing import sensitivity


def attribution(groups, tracks, report):
    records = []
    prefix, contributions = Counter(), Counter()
    for i in range(3):
        earlier, later = map(json.loads, tracks["aligned",i][0][2:])
        n, delta = Counter(), Counter()
        for block in groups:
            support = [_row(r) for r in block["support"]]
            targets = [_row(r) for r in block["targets"]]
            before = _evaluate(earlier,support,targets,False)
            after = _evaluate(later,support,targets,False)
            for raw,a,b in zip(block['targets'],before,after,strict=True):
                if a[2] != b[2]:
                    kind = "admit" if b[2] else "refuse"
                elif a[3] != b[3]:
                    kind = "keep" if b[3] else "reverse"
                else:
                    need(a[0]==b[0])
                    kind = "same"
                gain = a[0]-b[0]
                n[kind] += 1
                delta[kind] += gain
                if i==2 and kind=="admit":
                    prefix[tuple(raw[:2])] += 1
                    contributions["better" if gain>0 else "worse" if gain<0 else "tie"] += gain
                if kind!="same":
                    n["better" if gain>0 else "worse" if gain<0 else "tie"] += 1

        def unit(v):
            return round(v*1000/(2400*6*len(groups)),9)
        value = unit(sum(delta.values()))
        need(value == report["diagnostics"]["original_g3_vs_g2"]["line"][i])
        records.append(dict(line=i,changed=[k for k in ("entry","keep") if earlier[k]!=later[k]],
                            counts=n,contribution={k:unit(v) for k,v in delta.items()},gain=value))
    need(unit(sum(contributions.values()))==records[2]["gain"])
    print("Third lineage extra admissions by k,h0",dict(sorted(prefix.items())))
    print("Signed sums in 1/2400 units",dict(contributions))
    return records


def diagnose(folder):
    manifest = json.loads((folder/"replay.lock").read_bytes())
    split = json.loads(verified(folder/"split.lock",manifest["split"]))
    groups = json.loads(verified(folder/"development.json",split["development"]))["title"]
    tracks = sources()
    response = sensitivity(groups,tracks)
    for label,key,kind,columns,modes in (
            ("primary","decisions","decisions",("actual","rotated"),("cumulative","shifted")),
            ("secondary","feedback","fitted",("real","distorted"),("learned","rotated"))):
        data = json.loads(verified(folder/(key+".lock"),manifest[label]))["learning"]["title"]
        rows = sorted((r for r in data[kind] if r["arm"]=="aligned"),key=lambda r:r["line"])
        method = "policies" if label=="primary" else "paths"
        for name,col,mode in zip(("actual","rotated"),columns,modes,strict=True):
            need(response[label][name+"_digest"]==sha(pack([r[col] for r in rows])))
            need(response[label][name]==[[a["stack"][-1] for a in r[method][mode]] for r in rows])
    held = json.loads(verified(folder/"test.json",split["test"]))["title"]
    report = json.loads((folder/"results.json").read_bytes())["results"]["title"]["arms"]["aligned"]
    return pack(dict(development=response,original=attribution(held,tracks,report)))


if __name__=="__main__":
    path = Path(__file__).resolve().parent
    result = diagnose(path)
    if sys.argv[1:]==["--write"]:
        with (path/"diagnosis.json").open("xb") as out:
            out.write(result)
    else:
        need(sys.argv[1:]==[] and (path/"diagnosis.json").read_bytes()==result)
    print(sha(result))
