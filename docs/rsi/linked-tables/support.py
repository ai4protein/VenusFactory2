"""Predeclared feasibility checks. Top-one score differences are paired per outlet."""
from collections import Counter
from fractions import Fraction as Q
from source import need
from links import LABELS


def sign(row,mode):
    a,b=row["scores"][:2]
    if mode=="unique":
        return a[0]-b[0] if a[1]==b[1]==1 else 0
    if mode=="uniform":
        gap=Q(a[2],a[1])-Q(b[2],b[1])
        return (gap>0)-(gap<0)
    need(mode=="fixed")
    return a[0]-b[0]


def opportunity(pairs):
    # One physical contrast even if both orientations would be simulated later.
    return dict(w1_caption=sum(x>0 for x,y in pairs),w1_number=sum(x<0 for x,y in pairs),
                w2_caption=sum(y>0 for x,y in pairs),w2_number=sum(y<0 for x,y in pairs),
                w2_different=sum(bool(y) for x,y in pairs),
                informative_both=sum(bool(x*y) for x,y in pairs),
                flip=sum(x*y<0 for x,y in pairs),repeat=sum(x*y>0 for x,y in pairs),
                keep_vs_follow_w1=sum(x<0 and y!=0 for x,y in pairs),
                keep_vs_follow_w1_reversed=sum(x>0 and y!=0 for x,y in pairs))


def support(d):
    rows=d["groups"]
    n=len(rows)
    sizes=Counter(d["component"])
    need(n==d["status"].get("complete",0)==sum(sizes.values()))
    need(sum(d["status"].values())==d["selected"])
    docs=d["documents"]
    success=d["events"]["xml"].get("success",0)
    need(sum(docs.values())==success+docs.get("unavailable",0))
    need(len(rows)>0 or not sizes)
    by_mode={m:opportunity([(sign(g[1],m),sign(g[2],m)) for g in rows])
             for m in ("fixed","uniform","unique")}
    a=by_mode["fixed"]
    matrix={}
    for mode in by_mode:
        matrix[mode]=[[len({c for c,g in zip(d["component"],rows)
                            if sign(g[1],mode)==x and sign(g[2],mode)==y})
                      for y in (-1,0,1)] for x in (-1,0,1)]
    checks=dict(coverage=success>0 and success*20>=sum(docs.values())*19,
                complete=n>=40,components=len(sizes)>=30,
                largest=n>0 and max(sizes.values())*5<=n,
                both_directions=min(a[k] for k in ("w1_caption","w1_number","w2_caption","w2_number"))>=8,
                review=a["w2_different"]>=15,
                jointly_informative=a["informative_both"]>=12,
                repeat=a["repeat"]>=8,flip=a["flip"]>=8,
                retention_contrast=a["keep_vs_follow_w1"]>=12,
                rollback_sign=all(matrix[m][0][k]>=4 for k in (0,2) for m in ("fixed","uniform")),
                tie_resistance=all(by_mode["uniform"][k]>=8 for k in ("repeat","flip")))
    return dict(distinct_components_per_cell=matrix,checks=checks,advance=all(checks.values()),opportunities=by_mode,
                complete=n,components=len(sizes),largest=max(sizes.values(),default=0))


def detail(rows):
    out={}
    for i,label in enumerate(LABELS):
        items=[g["scores"][i] for g in rows]
        out[label]=dict(correct=sum(v[0] for v in items),
                        tied=sum(v[1]>1 for v in items),
                        uniform=str(sum(Q(v[2],v[1]) for v in items)),
                        unique_correct=sum(v[0] for v in items if v[1]==1))
    return dict(size=len(rows),split=sum(g["split"] for g in rows),
                partial=sum(g["partial"] for g in rows),
                candidates=dict(Counter(str(g["n"]) for g in rows)),
                chance=str(sum(Q(1,g["n"]) for g in rows)),methods=out)


def stats(d):
    return dict(support(d),windows=[detail([g[t] for g in d["groups"]]) for t in range(3)])
