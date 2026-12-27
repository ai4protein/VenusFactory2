"""Deterministic scoring of an explicitly released panel."""
from pathlib import Path
import sys

import numpy as np

from release import inputs, read, data, PANELS
from bank import decode
from tally import need, wire, digest, protect
from features import LIMIT, take
import episodes as e
import baselines
import writing as w
import trajectory as tr


def examples(vault,name,gate):
    blind,_,panels = inputs(vault)
    g = "diagnostic" if name=="diagnostic" else "1" if name=="fit" else str(PANELS.index(name)+1)
    folder = vault/"scoring"
    permit = data(folder/f"permit-{g}.json",None)
    need(permit["gate"]==gate and name in permit["projections"],"release permission")
    answers = data(folder/(name+".json"),permit["projections"][name])
    need(set(answers)=={str(k) for block in panels[name] for k in block},"score scope")
    manifest = data(vault/"numeric"/"manifest.json",blind["manifest"])
    for i,group in enumerate(panels[name]):
        for k in group:
            table = decode(read(vault/"numeric"/(str(k)+".bin")),manifest[str(k)])
            yield i,table,frozenset(answers[str(k)])


def rank(scores,truth):
    selected = take(scores)
    tied = int(len(selected)==LIMIT and int((scores>=scores[selected[-1]]).sum())>LIMIT)
    return sum(int(truth[i]) for i in selected),tied


def panel(rows,slopes,ref=None):
    summary = []
    bank = []
    for group,table,labels in rows:
        if group==len(summary):
            summary.append(dict(questions=0,available=0,hidden=0,reachable=0,empty_hidden=0,
                                uniform=0.,raw=[0]*15,ties=[0]*15,normalized=[0]*12))
            bank.append([])
        need(group==len(summary)-1,"block order")
        current = summary[-1]
        n = len(table.items)
        truth = np.fromiter((i in labels for i in table.items),dtype=np.bool_,count=n)
        hits = int(truth.sum())
        current["questions"] += 1
        current["available"] += min(LIMIT,n)
        current["hidden"] += len(labels)
        current["empty_hidden"] += int(not labels)
        current["reachable"] += hits
        current["uniform"] += min(LIMIT,n)*hits/max(1,n)
        x = table.normalized()
        x.setflags(write=False)
        truth.setflags(write=False)
        solo = tuple(rank(col,truth)[0] for col in x.T)
        raw = [rank(scores,truth) for scores in baselines.raw_scores(table,slopes)]
        for i,(value,tied) in enumerate(raw):
            current["raw"][i] += value
            current["ties"][i] += tied
        for i,value in enumerate(solo):
            current["normalized"][i] += value
        if ref is not None:
            bank[-1].append(e.Query(x,truth,raw[ref][0],solo))
    return bank,summary


def calibration(vault,gate):
    def rows():
        return examples(vault,"fit",gate)
    slopes = baselines.fit((table,out) for _,table,out in rows())
    _,audit = panel(rows(),slopes)
    counts = [sum(r["raw"][i] for r in audit) for i in range(15)]
    return dict(slopes=[list(r) for r in slopes],fit=audit,reference=baselines.select(counts))


def evaluate(vault,g):
    states,history,stamp,calls = tr.advance(vault,g-1,next_live=False)
    gate = digest(wire(stamp))
    name = PANELS[g-1]
    if g==1:
        fitted = calibration(vault,gate)
    else:
        fitted = tr.data(tr.snapshot(vault,1),None)["fitted"]
    questions,audit = panel(examples(vault,name,gate),fitted["slopes"],fitted["reference"])
    _,rows,paths = e.step(states,w.submissions(calls),g,panel=questions)
    for lines in rows.values():
        for row in lines:
            w.report(row["report"])
    record = dict(generation=g,panel=name,blocks=audit,fitted=fitted,decisions=rows,paths=paths)
    tr.close(vault,stamp,record)
    print("Closed",g,digest(wire(record)),len(paths),flush=True)


if __name__=="__main__":
    need(len(sys.argv)==3 and sys.argv[2] in ("1","2","3","4","5"),"phase")
    evaluate(Path(sys.argv[1]),int(sys.argv[2]))
