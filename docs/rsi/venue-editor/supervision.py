"""Matched tests of the gate on actual attempts to rewrite the editor."""
from math import fsum
import numpy as np

import evolution as e
from evolution import s, journals, PARENTS, source_rows
import decisions as d
from trajectories import programs, ROUNDS, PATHS


def bank(panel,ledger):
    """Each proposal competes with its own incumbent on the same new papers."""
    counts = panel["blocks"]
    rows = np.stack([source_rows(panel,name) for name in PARENTS])
    values,failed = [],[]
    for p in PATHS:
        line = ledger["history"][f"{p}-real"]
        differences, errors = [],[]
        for entry in line[1:]:
            before = s.apply(entry["parent"],rows)[3]
            after = s.apply(entry["child"] or entry["parent"],rows)[3]
            differences.append(journals((after-before)/4.,counts).mean(axis=0))
            errors.append(entry["child"] is None)
        values.append(differences)
        failed.append(errors)
    expected = (e.PATHS,e.GENS-1,len(counts))
    out = np.array(values)
    if out.shape!=expected:
        raise ValueError("Incomplete offer bank")
    return out, np.asarray(failed,dtype=bool)


def challenge(values, failures, width):
    """Apply each judge to the other paths. Journal order is the frozen hash order."""
    if width<1 or type(width) is not int or values.shape[:2]!=failures.shape:
        raise ValueError("Invalid matched comparison")
    n = values.shape[-1]
    groups = n//(6*width)
    if not groups:
        raise ValueError("Insufficient journals")
    use = groups*6*width
    z = np.rint(values[...,:use].reshape(*values.shape[:2],groups,6,width).mean(axis=-1))
    z = z.astype(np.int64)
    if np.any(z[failures]):
        raise ValueError("Failed proposal gave a nonzero gain")
    pick = np.asarray([[j for j in range(e.PATHS) if i!=j] for i in range(e.PATHS)])
    return (z[pick].reshape(e.PATHS,-1,groups,6),
            failures[pick].reshape(e.PATHS,-1,1),n-use)


def evaluate(values, failures, ledger, width=1):
    gains,absent,spare = challenge(values,failures,width)
    counts = [1]*gains.shape[-2]
    # Scores include a zero for failed slots. Branch diagnostics exclude these slots.
    default = [s.DEFAULT]*e.PATHS
    gates = {f"{a}/G{g}":programs(ledger,a,g,"installed") for a in ("real","masked","rotated")
             for g in ROUNDS}
    gates["default"] = default
    actions = {k:d.judge(v,gains) for k,v in gates.items()}
    for k in actions:
        actions[k] = np.where(absent,0,actions[k])
    scores = {k:d.value(gains,a).mean(axis=1) for k,a in actions.items()}
    report = dict(width=width,groups=len(counts),trailing_journals=spare,offers=int(failures.size),
                  failed=int(failures.sum()),paired_per_path=int(absent.shape[1]),by_gate={})
    for k,a in actions.items():
        summary = d.summary(gains,a,counts)
        summary["decisions"]["R"]["total"] -= int(absent.sum())*len(counts)
        summary["decisions"]["R"]["ties"] -= int(absent.sum())*len(counts)
        summary["cases"] -= int(absent.sum())*len(counts)
        summary["score_denominator"] = int(a.size)
        report["by_gate"][k] = summary
    g1,g3,g5 = [scores[f"real/G{g}"] for g in (1,3,5)]
    end = actions["real/G5"]
    initial = actions["real/G1"]
    report["changes"] = d.change_summary(gains,initial,end,counts)
    failed_count = int(absent.sum())*len(counts)
    report["changes"]["RR"]["count"] -= failed_count
    report["changes"]["RR"]["mean"] -= failed_count/end.size
    b,c,_,_ = d.components(gains,end)
    delta = d.compare(gains,initial,end)
    # Average over the matched offers before crossing paths and journal groups.
    pairs = {"G5-G1":g5-g1, "G5-G3":g5-g3, "G5-default":g5-scores["default"],
             "G5-masked":g5-scores["masked/G5"], "G5-rotated":g5-scores["rotated/G5"],
             "acceleration":(g5-2*g3+g1)/2,
             "withdraw":g5-((end>0)*(b+c)/2).mean(axis=1),
             "always_admit":g5-((b+c)/2).mean(axis=1), "zero":g5}
    for act in "RWA":
        pairs["terminal_"+act] = delta["loss_"+act].mean(axis=1)
    for g in range(2,6):
        pairs[f"G{g}-G{g-1}"] = scores[f"real/G{g}"]-scores[f"real/G{g-1}"]
    report["means"] = {k:float(v.mean()) for k,v in pairs.items()}
    return pairs,report


def historical(ledger):
    """Count actual attempts separately from matched transport to new journals."""
    report = {}
    for arm in ("real","fixed","rotated","masked"):
        summary = {}
        for g in range(2,6):
            rows = [ledger["history"][f"{p}-{arm}"][g-1] for p in PATHS]
            good = [v for v in rows if v["child"] is not None]
            results = [e.outer_record(v,False)["audit"] for v in good]
            kinds = ("false_refusal","false_acceptance","false_withdrawal","tie","none")
            summary[g] = dict(attempts=len(rows),failed=len(rows)-len(good),
                              actions={a:sum(v["action"]==a for v in good) for a in "RWA"},
                              mistakes={k:sum(v["error"]==k for v in results) for k in kinds},
                              regret_per_attempt=fsum(v["regret"] for v in results)/len(rows))
        report[arm] = summary
    return report
