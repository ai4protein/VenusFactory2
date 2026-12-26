"""Post hoc diagnostic of variation in the development decisions only.

The radius is an integer distance in coefficient space. It describes this
particular parameterization and never enters any adoption or assessment.
"""
import argparse
from collections import Counter
from pathlib import Path
from scripts.evidence_lab import (
    run_lineage as run, lineage_tables as tables, lineage_trace as trace,
    check_lineage_reachability as independent,
)

ACTIONS = ("R", "A", "W")
BASE = run.BASE
COMPONENTS = ("search", "gate")


def reachable(gate, a, b, radius):
    """All decisions attainable in a closed integer box around an incumbent.

    At a fixed continuation threshold the continuation score is affine
    in w. Its minimum and maximum occur at endpoints. The same holds for
    the trial and continuation thresholds. Admission and continuation
    can be optimized separately because they use disjoint parameters.
    """
    u, w, v = gate
    small = max(-100,u-radius), max(0,w-radius), max(-100,v-radius)
    large = min(100,u+radius), min(100,w+radius), min(100,v+radius)
    out = set()
    for limit in (small[0],large[0]):
        for weight in (small[1],large[1]):
            for final in (small[2],large[2]):
                out.add(run.policy.gate([limit,weight,final],a,b))
    return out


def distances(gate, a, b):
    if (type(gate) is not list or len(gate) != 3 or gate[1] < 0 or
            any(type(v) is not int or abs(v)>100 for v in gate) or
            any(type(row) is not list or len(row)!=16 or any(type(v) is not int for v in row)
                for row in (a,b))):
        raise ValueError("Bad gate or batch")
    result = dict.fromkeys(ACTIONS)
    for action in reachable(gate,a,b,200):
        low, high = -1, 200
        while high-low>1:
            middle = (low+high)//2
            if action in reachable(gate,a,b,middle):
                high = middle
            else:
                low = middle
        result[action] = high
    run.check(result==independent.distances(gate,a,b),"Reachability mismatch")
    return result


def row(path, g, history, component):
    event = history[g-1]
    gate = event["gate"]
    actual = event["action" if component=="search" else "gate_action"]
    data = event["scores"]
    if component=="gate":
        data = [r["supervision"] for r in data]
    a, b, c = [r["saving"] for r in data]
    changed = trace.changed(event,component)
    baseline = run.policy.gate(run.policy.BASE_GATE,a,b)
    d = distances(gate,a,b)
    prediction = run.policy.gate(gate,a,b)
    run.check(d[prediction]==0, "Current action")
    run.check(actual==prediction if not event["error"] else
              actual=="failed" and not any(a+b+c) and not changed, "Observed decision")
    # Only programs submitted strictly before the focal proposal are eligible.
    available = {tuple(e["proposal"]["gate"]) for e in history[:g-1] if e["proposal"]}
    previous = {run.policy.gate(list(k),a,b) for k in available}
    potential = {k for k in ACTIONS if d[k] is not None}
    run.check(previous|{baseline,prediction}<=potential,"Admissible action")
    scale = 2*16*run.TRADE*100
    if component=="gate":
        scale *= 2*(g-1)
    value = {"R":0,"W":sum(b),"A":sum(b)+sum(c)}
    def different(choice):
        return changed and ((choice=="A")!=(prediction=="A"))
    near = min((r for r in d.values() if r),default=None)
    inheritance = min((d[k] for k in potential if different(k)),default=None)
    return dict(path=path,generation=g,component=component,observed=actual,fixed=baseline,
                valid=int(not event["error"]),changed_offer=int(changed),
                u=gate[0],w=gate[1],v=gate[2],
                to_R=d["R"],to_A=d["A"],to_W=d["W"],
                nearest_alternative=near,nearest_inheritance=inheritance,
                possible_actions=len(potential),earlier_gates=len(available),
                earlier_action_changes=int(any(k!=prediction for k in previous)),
                earlier_inheritance_changes=int(any(map(different,previous))),
                fixed_action_changes=int(prediction!=baseline),
                fixed_inheritance_changes=int(different(baseline)),
                local_headroom_pp=(max(value[k] for k in potential)-value[prediction])/scale,
                unrestricted_pp=(max(value.values())-value[prediction])/scale)


def project(ledger):
    records = []
    for path in run.PATHS:
        history = ledger["histories"][str(path)+"-adaptive"]
        run.check(len(history)==5, "Incomplete history")
        for g in range(2,6):
            for component in COMPONENTS:
                records.append(row(path,g,history,component))
    return records


def summarize(records):
    out = {}
    for component in COMPONENTS:
        for first,last in [(2,2),(3,3),(4,4),(5,5),(2,4),(2,5)]:
            part = [r for r in records if r["component"]==component and first<=r["generation"]<=last]
            run.check(len(part)==12*(last-first+1), "Missing path")
            usable = [r for r in part if r["valid"]]
            endpoints = ("changed_offer","earlier_action_changes","earlier_inheritance_changes",
                         "fixed_action_changes","fixed_inheritance_changes")
            counts = {k:sum(r[k] for r in usable) for k in endpoints}
            for key in ("nearest_alternative","nearest_inheritance"):
                values = [r for r in usable if r[key] is not None]
                counts[key] = dict(count=len(values),paths=len({r["path"] for r in values}),
                                   radii=sorted(r[key] for r in values))
            out[f"{component}_{first}_{last}"] = dict(
                n=len(part),valid=len(usable),actions=dict(Counter(r["observed"] for r in part)),
                rigid=sum(r["possible_actions"]==1 for r in usable),
                room_pp=sum(r["local_headroom_pp"] for r in part)/len(part),
                unrestricted_pp=sum(r["unrestricted_pp"] for r in part)/len(part),**counts)
    return out


def run_check(write=False):
    frozen = run.read(BASE/"frozen.json")
    run.check(frozen["calls"]==run.digest(BASE/"locked.json"),"Development seal")
    lock = run.read(BASE/"locked.json")
    run.check(lock["decisions.json"]==run.digest(BASE/"decisions.json"),"Ledger")
    records = project(run.read(BASE/"decisions.json"))
    folder=BASE/"reachability"
    target=folder/"decisions.csv"
    run.check(folder.is_dir() and not folder.is_symlink() and not target.is_symlink()
              and {p.name for p in folder.iterdir()} <= {"README.md","decisions.csv","summary.json"},
              "Unexpected diagnostic file")
    expected=tables.encode(records)
    if write and not target.exists():
        with target.open("xb") as stream:
            stream.write(expected)
    run.check(target.read_bytes().replace(b"\r\n",b"\n")==expected,"Development table changed")
    files = [Path(__file__),Path(independent.__file__),BASE/"frozen.json",
             BASE/"reachability/decisions.csv",BASE/"reachability/README.md"]
    result = dict(files={p.relative_to(run.ROOT).as_posix():run.digest(p) for p in files},
                  summary=summarize(records))
    run.verify(BASE/"reachability/summary.json",result,create=write)
    print("Development diagnostic",len(records),run.digest(BASE/"reachability/summary.json"))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write",action="store_true")
    run_check(parser.parse_args().write)
