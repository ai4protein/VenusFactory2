"""Development replay on the already published anonymous record. No network."""
from collections import Counter
from fractions import Fraction
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "docs/rsi/section-review/decisions"
sys.path[:0] = [str(ROOT / "src"), str(DATA)]
from agent.scientist.evidence_lab import paired_review as pr
import gate
import independent
import portable

SOURCE = "807d72607aec8daf5135bacd1a9e1235e81beea0e5a1948f89be4d64314cc22f"
RESULT = "780ab54b1f9a21e98c40b9c3e05ee216c5763931b1c0ac0bf43d5bd341c6813c"
METHODS = ("automatic", "admission", "retention", "whole_latest",
           "whole_history", "split_latest", "split_history")
NAMES = {pr.UNCHANGED: "same", pr.ADMISSION: "entry", pr.RETENTION: "keep", pr.BOTH: "both"}


def vote(rule, windows, original):
    enter, _ = gate.choice(rule[0], windows[:1], original)
    restore, _ = gate.choice(rule[1], windows[:2], 1-original)
    return pr.Choice(enter, not restore)


def matched(rows, round_id, rotate, active, submitted):
    cases = []
    count = len(rows)
    for j, row in enumerate(rows):
        target = rows[(j+count//2)%count] if rotate else row
        for k, windows in enumerate(row):
            for a in (0, 1):
                trial, audit = (Fraction(w[1-a][0]-w[a][0], 2) for w in target[k][1:])
                case = pr.Matched(f"{round_id}.{j}.{k}.{a}", vote(active, windows, a),
                                  vote(submitted, windows, a), trial, audit)
                cases.append(case)
    return pr.Batch(round_id, tuple(cases))


def choose(method, active, submitted, train, rotated):
    if method in ("automatic","admission","retention"):
        return dict(automatic=pr.BOTH, admission=pr.ADMISSION, retention=pr.RETENTION)[method]
    if method not in METHODS:
        raise ValueError("Unknown comparison")
    start = len(train)-1 if method.endswith("latest") else 0
    blocks = tuple(matched(train[i], i, rotated, active, submitted) for i in range(start,len(train)))
    review = pr.adjudicate(blocks, before=len(train))
    if method.startswith("whole"):
        parent, _, _, joint = review.alternatives
        return pr.BOTH if joint.improves(parent) else pr.UNCHANGED
    return review.selected


def trajectory(method, train, original, arm):
    snapshots = [tuple(original["g0"])]
    edits = []
    for t in range(1,4):
        parent = snapshots[-1]
        submitted = original[f"g{t}_{arm}"]
        mask = choose(method, parent, submitted, train[:t], arm=="rotated")
        current = (submitted[0] if mask.entry else parent[0], submitted[1] if mask.keep else parent[1])
        actual = pr.Choice(parent[0]!=current[0], parent[1]!=current[1])
        snapshots.append(current)
        edits.append(NAMES[actual])
    return snapshots, edits


def study():
    raw = (DATA / "study.json").read_bytes()
    prior = (DATA / "analysis.json").read_bytes()
    gate.need(portable.digest(raw)==SOURCE and portable.digest(prior)==RESULT)
    data = json.loads(raw)
    portable.sources(data["sources"])
    blocks = [portable.restore(b) for b in data["panels"]]
    training = [b[1] for b in blocks[:3]]
    authors = portable.reconstruct(blocks[:3],data["revisions"])
    gate.need(authors["valid"]==[0,1,2])
    logs = {}
    for method in METHODS:
        for arm in ("linked","rotated"):
            logs[arm,method] = [trajectory(method, training, line, arm) for line in authors["trajectories"]]
    reference = json.loads(prior)["tables"]["primary"]["tables"]
    check = blocks[3][1]
    out = {}
    for (arm,method), histories in logs.items():
        replay = []
        for t in range(4):
            rules = [traj[t] for traj, _ in histories]
            observed = independent.simulate(check,rules)[0]
            if method=="automatic" or t==0:
                key = f"g{t}_{arm}" if t else "g0"
                gate.need(observed==reference[key])
            replay.append({k:observed[k] for k in ("raw","byline","bypair","forced")})
        edits = [seq for _,seq in histories]
        counts = Counter(item for seq in edits for item in seq)
        out.setdefault(arm,{})[method] = dict(scores=replay,edits=edits,counts=dict(counts))
    return dict(source=SOURCE,actual_denominator=len(check)*72,
                forced_denominator=len(check)*36,arms=out)


def main():
    result = study()
    for arm,table in result["arms"].items():
        for method,record in table.items():
            obs = record["scores"]
            print(arm,method,[r["raw"] for r in obs],obs[-1]["forced"],record["counts"],obs[-1]["byline"])
    print(portable.digest(portable.pack(result)))


if __name__=="__main__":
    main()
