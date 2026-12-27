"""Generate compact comparison tables from a verified fold-level aggregate.

The independent recount below differences fold values before averaging.
"""
import csv
from fractions import Fraction
from itertools import permutations
import json
from pathlib import Path
import sys

from run_review import recalculate
from corpus import digest, require

ORDER = tuple(permutations(range(4)))
BROKEN = [i for i,t in enumerate(ORDER) if all(a!=b for a,b in zip(t, range(4)))]
MEASURES = ("level","pairing","adaptation","change_at_prior","pairing_at_prior",
            "pooled","inner","blind","lead","uniform")
GATES = ("trial","installation","retention")


def remeasure(row, ordering):
    a = [Fraction(v) for v in row["full"]]
    b = [Fraction(v) for v in row["constant"]]
    gap = sum(a[0]-a[i] for i in ordering)/len(ordering)
    transform = sum((a[0]-b[0])-(a[i]-b[i]) for i in ordering)/len(ordering)
    return (a[0], gap, a[0]-Fraction(row["origin"]), a[0]-b[0], transform,
            *(a[0]-Fraction(row[name]) for name in MEASURES[5:]))


def per_hundred(value):
    return round(float(100*value/1440),8)


def tables(blob):
    published = recalculate(blob)
    rows = json.loads(blob)["folds"]
    output = {
        "performance":[("layout","comparison","fold","checkpoint",*MEASURES)],
        "changes":[("layout","comparison","fold","measure","early","late","total")],
        "assignments":[("layout","comparison","permutation","pairing_change")],
        "attribution":[("layout","replacement_order",*GATES,"net")],
        "assessments":[("layout","comparison","criterion","passed")]}
    signal = {}
    for name, folds in rows.items():
        deltas = [Fraction(f["path"][4]["full"][0])-Fraction(f["path"][0]["full"][0]) for f in folds]
        for rule in ("forward","backward"):
            parts = [sum(map(Fraction,col))/4 for col in zip(*(f[rule] for f in folds))]
            require(sum(parts)==sum(deltas)/4)
            require(list(map(per_hundred,parts)) == published["layouts"][name]["all"][rule])
            output["attribution"].append((name,rule,*map(per_hundred,parts),per_hundred(sum(parts))))
        for kind, idx in (("all",range(24)),("broken",BROKEN)):
            reported = published["layouts"][name][kind]
            per_fold = [[remeasure(row,idx) for row in f["path"]] for f in folds]
            overall = [tuple(sum(col)/4 for col in zip(*grp,strict=True)) for grp in zip(*per_fold,strict=True)]
            for pos, p in enumerate(overall):
                require(dict(zip(MEASURES,map(per_hundred,p)))==reported["points"][pos])
            for label,path in zip(("1","2","3","4","mean"),[*per_fold,overall],strict=True):
                for pos, p in enumerate(path,1):
                    output["performance"].append((name,kind,label,pos,*map(per_hundred,p)))
                for j in range(2):
                    span = [per_hundred(path[b][j]-path[a][j]) for a,b in ((0,2),(2,4),(0,4))]
                    target = reported["changes"] if label=="mean" else reported["spans_by_fold"][int(label)-1]
                    require(span==target[MEASURES[j]])
                    output["changes"].append((name,kind,label,MEASURES[j],*span))
            for k, i in enumerate(idx):
                by_perm = sum(d-Fraction(f["path"][4]["full"][i])+Fraction(f["path"][0]["full"][i])
                              for d,f in zip(deltas,folds,strict=True))/4
                require(per_hundred(by_perm)==reported["changes_by_assignment"][k])
                output["assignments"].append((name,kind,"p"+"".join(map(str,ORDER[i])),per_hundred(by_perm)))
            criteria = {}
            for i,metric in enumerate(MEASURES[:2]):
                criteria["both_spans_"+metric] = overall[4][i]>overall[2][i]>overall[0][i]
                criteria["all_folds_"+metric] = all(f[4][i]>f[0][i] for f in per_fold)
            for i in range(5,10):
                criteria["beat_"+MEASURES[i]] = overall[4][i]>0
            require(all(criteria.values())==reported["passed"])
            for key, flag in criteria.items():
                output["assessments"].append((name,kind,key,int(flag)))
            if name=="hash" and kind=="all":
                signal["primary"] = all(criteria.values())
                signal["fixed_intercept_level"] = overall[-1][3]>0
                signal["fixed_intercept_pairing"] = overall[-1][4]>0
            if name=="hash_reverse" and kind=="all":
                for j,m in enumerate(MEASURES[:2]):
                    signal["reverse_"+m] = overall[-1][j]>overall[0][j]
    require(len(signal)==5 and all(signal.values())==published["signal"])
    for key,flag in signal.items():
        output["assessments"].append(("combined","all",key,int(flag)))
    return output


def export(blob, directory):
    data = tables(blob)
    directory.mkdir(parents=True,exist_ok=False)
    stamps = {}
    for name, rows in data.items():
        file = directory/(name+".csv")
        with file.open("x",encoding="utf-8",newline="") as fh:
            csv.writer(fh,lineterminator="\n").writerows(rows)
        stamps[name] = digest(file.read_bytes())
    meta = dict(source=digest(blob),tables=stamps)
    raw = (json.dumps(meta,sort_keys=True,indent=2)+"\n").encode()
    (directory/"manifest.json").write_bytes(raw)
    return digest(raw)


if __name__ == "__main__":
    if len(sys.argv)!=3:
        raise SystemExit("Use aggregate file and new output directory")
    print(export(Path(sys.argv[1]).read_bytes(),Path(sys.argv[2])))
