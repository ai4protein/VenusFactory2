"""Distinguish panel differences from the change between two fixed versions."""
from fractions import Fraction
from pathlib import Path
import sys

import audit_tables as audit
import check_path
import decisions
import episodes as e
import evaluation
import evidence
import learning as l
import numeric_replay as numeric
import recount
import scientist_replay as api
from tally import ROOT, digest, need, protect, wire
import trajectory as tr
import writing as w

PLAN = "64e7d81ccffa0b04b41dc6910c21d11ca433215c0d6a840f34d3f7b25ce8c05e"
START = l.fingerprint(l.START)
PINS = (
    "0893bbee45aad674e9a6da8ee58ad7771fd0d7eab1556b7841b30d21655844dd",
    "57d70e3e731f4a3e1a139d8a1eeffc98daaeb8981416bc7f93840267bce66f02",
    "ec421b6d987917ba4b1ba970bcbf71a5f5f84b8a618442b229c1e5ac166db4e1",
    "0946a86927cdaaac8693a28e33f4655e49d1a01895072e253719fa4b0c96132b",
    "5155ce58c3a3443a0daf520cfba26df63941d92d5750063588ff65e77c891bc1",
)


def groups(g):
    for a in w.ARMS[:1] if g==1 else w.ARMS:
        for i in w.LINES:
            yield a,i,dict(g=g,arm="shared" if g==1 else a,line=i)


def reference(rec):
    base = rec["fitted"]["reference"]
    return sum(row["raw"][base] for row in rec["blocks"])


def ceilings(records):
    totals = api.verify(records)
    result = []
    for g,(rec,obs) in enumerate(zip(records,totals,strict=True),1):
        if not rec["blocks"]:
            continue
        slots = sum(r["questions"] for r in rec["blocks"])*5
        for a,i,key in groups(g):
            row = rec["decisions"][a][i]
            parent = api.counts(rec["paths"][row["parent"]])
            old = sum(parent)
            paid = obs[a][i]
            top = old
            if row["upper"] is not None:
                candidate = api.counts(rec["paths"][l.fingerprint(row["program"])])
                top = max(sum(candidate[1:j])+parent[0]+sum(parent[j:]) for j in range(1,5))
                need((top-paid)*4*e.PRICE == slots*sum(row["upper"]["costs"]), "upper loss")
            else:
                need(paid==old, "unavailable change")
            ref = reference(rec)
            result.append(dict(**key,status=row["status"],slots=slots,reference=ref,
                incumbent=old,change=paid-old,assigned=paid,loss=top-paid,
                bound=top,bound_minus_reference=top-ref))
    return result


def methods(records):
    need(1<=len(records)<=5 and records[-1]["blocks"],"panel")
    pool = {START:l.START}
    for g,r in enumerate(records,1):
        need(r["generation"]==g, "order")
        for rows in r["decisions"].values():
            for row in rows:
                p = row["program"]
                if p is not None:
                    pool[l.fingerprint(p)] = p
    return pool


def header(records):
    need(digest((ROOT/"FORWARD.md").read_bytes())==PLAN, "panel protocol")
    return dict(plan=PLAN,records=[digest(wire(r)) for r in records])


def build(records,panel):
    """Generate only additional observations not already in the primary archive."""
    pool = methods(records)
    newest = records[-1]
    _,width,_ = e.blocks(panel)
    need(len(panel)==len(newest["blocks"]) and
         all(b["questions"]==width for b in newest["blocks"]),"later panel")
    extra = {pid:e.lower(panel,p) for pid,p in pool.items() if pid not in newest["paths"]}
    return dict(**header(records),extra=extra)


def match(records,item):
    current = records[-1]
    pool = methods(records)
    need(set(item)=={"plan","records","extra"} and item["plan"]==PLAN and
         item["records"]==header(records)["records"],"earlier record mismatch")
    paths = current["paths"]
    extra = item["extra"]
    need(type(extra) is dict and set(extra)==set(pool)-set(paths) and set(paths)<=set(pool),
         "version set")
    all_paths = {**paths,**extra}
    numeric.bindings(current["fitted"],dict(current,paths=all_paths))
    scores = {}
    for pid,path in all_paths.items():
        check_path.verify(pool[pid],path,current["blocks"][0]["questions"])
        pairs = pool[pid]["pairs"]
        if not any(p[2] for p in pairs):
            for j,row in enumerate(path):
                used = [k for k,wgt in enumerate(row["weights"]) if wgt]
                if len(used)==1 and row["weights"][used[0]]>0:
                    known = [b["normalized"][used[0]] for b in current["blocks"][4*j:4*j+4]]
                    need(row["own"]==known,"singleton hit mismatch")
        scores[pid] = decisions.path_report(path)
        scores[pid]["stages"] = stages(path)
    return scores


def stages(path):
    """Signed hits above reference, with the preliminary window kept separate."""
    output = {}
    for j,name in enumerate(("preliminary","trial","monitor","follow_up")):
        use = [j>0 and row["action"]>=j for row in path]
        gain = [row["own"][j]-row["base"][j] for row in path]
        output["forced_"+name] = sum(gain)
        output["reviewed_"+name] = sum(v for v,b in zip(gain,use,strict=True) if b)
        output["assigned_"+name] = sum(use)
    return output


def rate(entry,name):
    return Fraction(100*(entry[name]-entry["reference"]),entry["slots"])


def history(records,supplements):
    need(len(records)==len(supplements) and records,"complete series")
    decisions.development(records)
    versions,changes = [],[]
    points = {}
    for g,item in enumerate(supplements,1):
        observed = records[g-1]
        perf = match(records[:g],item)
        slots = 5*sum(b["questions"] for b in observed["blocks"])
        ref = reference(observed)
        for a,i,key in groups(g):
            for kind in ("submitted","installed"):
                for source,r in enumerate(records[:g],1):
                    d = r["decisions"][a][i]
                    tag = d["installed"] if kind=="installed" else l.fingerprint(d["program"] or l.START)
                    s = perf[tag]
                    need(s["reference_hits"]==ref,"reference drift")
                    point = dict(**key,source=source,kind=kind,status=d["status"],slots=slots,
                                 reference=ref,forced_hits=s["forced_hits"],reviewed_hits=s["realized_hits"],
                                 **s["stages"])
                    points[g,a,i,kind,source] = point
                    versions.append(point)
                if g==1:
                    continue
                for mode in ("forced","reviewed"):
                    metric = mode+"_hits"
                    old = rate(points[g-1,w.ARMS[0] if g==2 else a,i,kind,g-1],metric)
                    previous = rate(points[g,a,i,kind,g-1],metric)
                    actual = rate(points[g,a,i,kind,g],metric)
                    start = rate(points[g,a,i,kind,1],metric)
                    changes.append(dict(**key,kind=kind,mode=mode,calendar=float(previous-old),
                        version=float(actual-previous),total=float(actual-old),
                        over_start=float(actual-start)))
    return dict(ceilings=ceilings(records),versions=versions,changes=changes)


def measured(vault,g):
    need(type(g) is int and 1<=g<=5,"generation")
    items,_ = numeric.verified(vault,g)
    records = [a["evaluation"] for a in items]
    latest = records[-1]
    fitted = latest["fitted"]
    gate = tr.permissions(vault,g)
    def questions():
        return evaluation.examples(vault,latest["panel"],gate)
    panel,summary = evaluation.panel(questions(),fitted["slopes"],fitted["reference"])
    need(wire(summary)==wire(latest["blocks"]),"same evaluation panel")
    item = build(records,panel)
    match(records,item)
    checked = recount.recount(questions(),summary,fitted,methods(records),item["extra"])
    protect(vault/f"forward-{g}.json",wire(item))
    print(g,digest(wire(item)),checked,flush=True)


def confirmed(records,supplements):
    need(type(supplements) is list and len(records)==len(supplements)==len(PINS) and
         tuple(digest(wire(v)) for v in supplements)==PINS,"forward measurement commitments")
    return history(records,supplements)


def reduce_locally(vault):
    items,_ = numeric.verified(vault,5)
    records = [item["evaluation"] for item in items]
    supplements = [tr.data(vault/f"forward-{g}.json",pin) for g,pin in enumerate(PINS,1)]
    confirmed(records,supplements)
    payload = wire(supplements)
    protect(vault/"anonymous_forward.json",payload)
    return digest(payload)


def export(folder,source,destination):
    index = (folder/"evidence.json").read_bytes()
    need(digest(index)==evidence.RELEASE_INDEX,"released archive")
    evidence.inspect(folder)
    pins = tr.data(folder/"evidence.json",digest(index))["files"]
    records = [tr.data(folder/f,pins[f])["evaluation"] for f in
               (f"generation_{g}.json" for g in range(1,6))]
    supplements = tr.data(source,None)
    result = confirmed(records,supplements)
    hashes = audit.write(destination,result)
    protect(destination/"forward.json", wire(dict(evidence=digest(index),
            supplements=digest(wire(supplements)),tables=hashes)))


if __name__=="__main__":
    if len(sys.argv)==4 and sys.argv[1]=="measure":
        measured(Path(sys.argv[2]),int(sys.argv[3]))
    else:
        need(len(sys.argv)==5 and sys.argv[1]=="tables","usage")
        export(*(Path(k) for k in sys.argv[2:]))
