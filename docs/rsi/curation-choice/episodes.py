"""Independent review of mutually exclusive literature screening versions."""
import sys
from pathlib import Path
from collections import Counter

from corpus import HERE, need, pack, sha, acquire, project, save

LIB = HERE.parents[2]/"src"/"agent"/"scientist"/"evidence_lab"
sys.path.insert(0,str(LIB.parent))
from evidence_lab.curation_gate import Gate, features
import audit_gate

RAW = dict(adopt="x",revert="y")
LOCAL = dict(adopt=["add","x","ba"],revert=["add","y","br"])


def methods():
    files = [HERE/k for k in ("DESIGN.md","corpus.py","sources.json","episodes.py","audit_gate.py")]
    files += [LIB/k for k in ("curation_gate.py","offline_replay.py","return_policy.py")]
    return sha(pack({p.name:sha(p.read_bytes()) for p in files}))


def loss(half):
    n = len(half)
    return [(sum((row[i]-1000*row[3])**2 for row in half)+n//2)//n for i in range(3)]


def costs(rows):
    need(type(rows) is list and len(rows)==12)
    for row in rows:
        need(type(row) is list and len(row)==4 and all(type(z) is int for z in row))
        need(all(0<=p<=1000 for p in row[:3]) and row[3] in (0,1))
    return [loss(rows[:4]),loss(rows[4:])]


def pairs(groups):
    return [costs(p) for group in groups for p in group]


def first(cost):
    return cost.index(min(cost))


def assess(waves):
    """This gate sees development only, including all declined alternatives."""
    previous, summary = [], []
    totals = Counter()
    for wave in waves:
        values = pairs(wave)
        count = Counter()
        for screen,audit in values:
            w,z = first(screen),first(audit)
            count["decisions"] += 1
            count[f"selected_{w}"] += 1
            if screen.count(screen[w])==1:
                count[f"strict_screen_{w}"] += 1
            if audit.count(audit[z])==1:
                count[f"strict_audit_{z}"] += 1
            for j in (1,2):
                count[f"harmful_{j}"] += int(w==j and audit[j]>audit[0])
                count[f"missed_{j}"] += int(w!=j and audit[j]<audit[w])
            need(features(screen,previous)==audit_gate.measures(screen,previous))
            need(Gate(RAW).choose(screen,previous)==w)
            revised = Gate(LOCAL).choose(screen,previous)
            need(revised==audit_gate.choice(LOCAL,screen,previous))
            count["correction_changes"] += int(revised!=w)
        count["all_winners"] = int(all(count[f"selected_{i}"] for i in range(3)))
        summary.append(count)
        totals.update(count)
        previous.extend(values)
    checks = dict(
        balanced=len(waves)==4 and all(len(w)==6 and all(len(g)==3 for g in w) for w in waves),
        winners=all(totals[f"strict_{stage}_{i}"]>=3 for stage in ("screen","audit") for i in range(3)),
        errors=all(totals[f"{kind}_{j}"]>=2 for kind in ("harmful","missed") for j in (1,2)),
        spread=totals["all_winners"]>=3, changes=totals["correction_changes"]>=1)
    return dict(waves=summary,totals=totals,checks=checks,passed=all(checks.values()))


def prepare(root):
    root.mkdir()
    data = acquire(root)
    flow,waves,test = project(data)
    need(not test)
    status = assess(waves)
    record = dict(methods=methods(),flow=flow,opportunity=status,
                  passed=flow["census"]["capacity"] and status["passed"])
    print(flow,status["totals"],status["checks"],flush=True)
    pin = dict(panel=save(root/"development.json",waves),screen=save(root/"screen.json",record),
               receipts=sha((root/"download.jsonl").read_bytes()))
    print(save(root/"development.lock",pin))


if __name__=="__main__":
    need(len(sys.argv)==2)
    prepare(Path(sys.argv[1]))
