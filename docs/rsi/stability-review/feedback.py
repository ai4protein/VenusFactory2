"""Secondary action calibration. No data-dependent changes to the primary protocol."""
from collections import Counter, defaultdict
from fractions import Fraction
import json
from pathlib import Path
import sys

from forecast import ARMS, forecast, loss, sources, verified
from access import need, pack, sha
from upgrade import load_development, shape
from assess import estimate, per_paper
from agent.scientist.evidence_lab.action_feedback import initial

VARIANTS = ("learned", "raw", "rotated")
LABELS = ("accept", "rollback")


def distort(groups):
    # Only the two follow-up groups rotate. Do not use a screen target as donor.
    need(len(groups) == 2)
    other = json.loads(pack(groups))
    strata = defaultdict(list)
    for j, group in enumerate(groups):
        for i, row in enumerate(group["targets"]):
            strata[row[0]].append((j,i))
    changed = 0
    for where in strata.values():
        for (j,i),(a,b) in zip(where,where[1:]+where[:1],strict=True):
            row = other[j]["targets"][i]
            future = groups[a]["targets"][b][2:]
            changed += int(row[2:] != future)
            row[2:] = future
    return other, changed


def pair(rows, stack, offer):
    incumbent = stack[-1]
    def gain(k):
        return sum(row[incumbent]-row[k] for row in rows)
    return (gain(offer), gain(stack[-2]) if len(stack)>1 else None)


def errors(action, gains):
    if action == "reject":
        return "missed" if max(x for x in gains if x is not None)>0 else "hold"
    v = gains[LABELS.index(action)]
    return "harmful" if v < 0 else "helpful" if v > 0 else "tie"


def text(pair):
    return [str(x) if x is not None else None for x in pair]


def learn(rows, noisy, variant):
    need(variant in VARIANTS)
    state = initial()
    history = []
    # Recompute offsets from all closed, feasible decisions to check the update.
    residuals = [[],[]]
    for g in range(1,4):
        i = 4*(g-1)
        prior = state.stack
        offsets = tuple(Fraction(sum(r),1+len(r)) for r in residuals)
        need(state.bias == offsets)
        screen = pair(rows[i:i+2],prior,g)
        mode = "raw" if variant=="raw" else "learned"
        ticket = state.begin(g,*screen,mode=mode)
        scores = tuple((Fraction(x) if mode=="raw" else x+b) if x is not None else None
                       for x,b in zip(screen,offsets,strict=True))
        options = [(Fraction(0),"reject",prior)]
        if scores[1] is not None:
            options.append((scores[1],"rollback",prior[:-1]))
        options.append((scores[0],"accept",prior+(g,)))
        _, act, stack = max(options,key=lambda o:o[0])
        need(ticket.scores == scores and ticket.action==act and ticket.stack==stack)
        feedback = noisy if variant=="rotated" else rows
        later = pair(feedback[i+2:i+4],prior,g)
        state = ticket.close(*later)
        need(state.stack==stack)
        for j,m in enumerate(screen):
            if m is not None:
                residuals[j].append(later[j]-m)
        history.append(dict(prior=prior,screen=screen,bias=text(offsets),scores=text(scores),
                            action=act,stack=stack,feedback=later,event=errors(act,later),
                            next_bias=text(state.bias)))
    need(state.bias==tuple(Fraction(sum(r),1+len(r)) for r in residuals))
    return history


def train(data, tracks):
    alternate = []
    shifts = []
    for j in (0,4,8):
        distorted, n = distort(data[j+2:j+4])
        alternate += data[j:j+2]+distorted
        shifts.append(n)
    fitted = []
    for (arm,i), (_,programs) in tracks.items():
        def costs(groups):
            return [[loss(p,b,"entry") for p in programs] for b in map(pack,groups)]
        real, noisy = costs(data), costs(alternate)
        paths = {mode:learn(real,noisy,mode) for mode in VARIANTS}
        first = [p[0]["stack"] for p in paths.values()]
        need(first[0]==first[1]==first[2])
        fitted.append(dict(arm=arm,line=i,real=real,distorted=noisy,paths=paths))
    return dict(changed=shifts, fitted=fitted)


def lock(folder, split_hash):
    _,_,data = load_development(folder, split_hash)
    tracks = sources()
    return pack(dict(split=split_hash,learning={k:train(v,tracks) for k,v in data.items()}))


def evaluate_arm(arm, learned, tracks, blocks):
    n = len(blocks)
    table = {}
    judgments = {m:[] for m in VARIANTS}
    histories = {r["line"]:r["paths"] for r in learned if r["arm"]==arm}
    changes = {m:[Counter() for _ in range(3)] for m in VARIANTS[1:]}
    for i in range(3):
        programs = tracks[arm,i][1]
        costs = [[loss(p,b,"entry") for p in programs] for b in blocks]
        for m in VARIANTS:
            table[m,0,i] = [v[0] for v in costs]
            records = []
            for g, action in enumerate(histories[i][m],1):
                k = action["stack"][-1]
                table[m,g,i] = [v[k] for v in costs]
                gains = pair(costs,action["prior"],g)
                gain = 0 if action["action"]=="reject" else gains[LABELS.index(action["action"])]
                best = max([0]+[x for x in gains if x is not None])
                records.append(dict(action=action["action"],event=errors(action["action"],gains),
                                    gain=per_paper(gain,n),regret=per_paper(best-gain,n)))
                if m=="learned":
                    continue
                actual = histories[i]["learned"][g-1]
                counts = changes[m][g-1]
                counts["common_parent"] += int(action["prior"]==actual["prior"])
                counts["different_choice_same_parent"] += int(action["prior"]==actual["prior"]
                                                               and action["action"]!=actual["action"])
                a = programs[actual["stack"][-1]]
                b = programs[k]
                counts["different_program"] += int(a!=b)
                counts["different_path"] += sum(int(x[3][2]!=y[3][2]) for block in blocks
                    for x,y in zip(forecast(a,block),forecast(b,block),strict=True))
            judgments[m].append(records)
    averages = {m:[per_paper(sum(sum(table[m,g,i]) for i in range(3)),n*3)
                   for g in range(4)] for m in VARIANTS}

    def contrast(g, mode, ref, earlier=False):
        rows = []
        for i in range(3):
            gain = [u-v for u,v in zip(table[mode,ref,i],table["learned",g,i],strict=True)]
            if earlier:
                gain = [d-u+v for d,u,v in zip(gain,table[mode,2,i],table["learned",2,i],strict=True)]
            rows.append(gain)
        return estimate(rows)

    effects = {"step"+str(g):contrast(g,"learned",g-1) for g in (1,2,3)}
    for m in VARIANTS[1:]:
        effects[m+"2"] = contrast(2,m,2)
        effects[m+"3"] = contrast(3,m,3)
        effects[m+"_growth"] = contrast(3,m,3,True)
    passed = all(v["ci"][0]>0 for v in effects.values()) and all(
        changes[m][-1]["different_path"]>0 for m in VARIANTS[1:])
    return dict(loss=averages, effects=effects, changes=changes,
                actions=judgments, passed=passed)


def score(folder, split_hash, decision_hash):
    frozen = verified(folder/"feedback.lock", decision_hash)
    need(frozen==lock(folder,split_hash))
    split, info, _ = load_development(folder,split_hash)
    held = json.loads(verified(folder/"test.json",split["test"]))
    shape(held,info["tasks"],info["groups_per_task"]-12)
    tracks = sources()
    results = {}
    for k,data in json.loads(frozen)["learning"].items():
        blocks = list(map(pack,held[k]))
        results[k] = {arm:evaluate_arm(arm,data["fitted"],tracks,blocks) for arm in ARMS}
    passed = len(results)==2 and all(v["aligned"]["passed"] for v in results.values())
    return pack(dict(decisions=decision_hash,results=results,all_gates=passed))


if __name__=="__main__":
    folder = Path(sys.argv[1]).resolve()
    if len(sys.argv)==3:
        name, blob = "feedback.lock", lock(folder,sys.argv[2])
    else:
        name, blob = "feedback.json", score(folder,*sys.argv[2:])
    with (folder/name).open("xb") as handle:
        handle.write(blob)
    print(name,sha(blob))
