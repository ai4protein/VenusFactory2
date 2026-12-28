"""Development information, supervised references and replay of program changes."""
from collections import defaultdict
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent
LIB = HERE.parents[2]/"src"
sys.path.insert(0,str(LIB))
from agent.scientist.evidence_lab.revision_calibration import (
    ACTIONS, MOVES, PREDICTIONS, START, Program, Stack, blend, choose, hits, validate, check as need)
sys.path.pop(0)

ARMS = ("linked","reassigned","uninformed")
METRICS = ("yield","adoption","refusal","reversal","regret")


def pack(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def sha(raw):
    return sha256(raw).hexdigest()


def save(path,value):
    raw = pack(value)
    with path.open("xb") as f:
        f.write(raw)
    return sha(raw)


def load(part,pin):
    raw = (HERE/(part+".json")).read_bytes()
    need(sha(raw)==pin)
    panel = json.loads(raw)
    need((len(panel),sum(map(len,panel)))=={"development":(63,376),"calibration":(61,534)}[part])
    for journal in panel:
        need(journal)
        for task in journal:
            need(len(task)==3)
            for ranks,y in task:
                need(y is not None)
                validate(ranks,y)
    return panel


def waves(panel):
    groups = [[] for _ in range(4)]
    for j in sorted(range(len(panel)),key=lambda j:-len(panel[j])):
        bucket = min(groups,key=lambda g:(sum(len(panel[i]) for i in g),len(g)))
        bucket.append(j)
    need(all(groups))
    return groups


def act(program,task,audit=False):
    first,second,(target,_) = task
    out = choose(program,first,second,target)
    if audit:
        import oracle
        oracle.check(program.export(),first,second,target,out)
    return out


def values(out,truth):
    return tuple(None if pair is None else hits(pair,truth)
                 for pair in (out.current,out.proposal,out.previous))


def measures(action,returns):
    c,p,r = returns
    selected = dict(accept=p,retain=c,rollback=r)[action]
    best = max(x for x in returns if x is not None)
    costs = {k:0 for k in ACTIONS}
    costs[action] = max(0,c-selected) if action!="retain" else best-c
    return [selected,*[costs[a] for a in ACTIONS],best-selected]


def history(stack, wave, arm, audit=False):
    """Preserve the vector of returns, action and set of legal alternatives."""
    need(arm in ARMS)
    groups = defaultdict(list)
    for journal in wave:
        for task in journal:
            out = act(stack.current,task,audit)
            old = act(stack.previous,task,audit) if stack.previous else None
            ranks,y = task[-1]
            record = [*values(out,y),hits(old.pair(),y) if old else None,
                      *[hits(row[:2],y) for row in ranks]]
            key = (out.action,out.proposal is not None,out.previous is not None)
            groups[key].append((out.evidence,record))
    by_action = defaultdict(lambda:[0]*8)
    table = defaultdict(lambda:[0]*5)
    totals = [0]*4
    changed = movable = 0
    for (action,has_p,has_r), items in groups.items():
        shift = int(arm=="reassigned")
        movable += len(items) if len(items)>1 else 0
        for i,(evidence,original) in enumerate(items):
            outcome = items[(i+shift)%len(items)][1]
            changed += outcome != original
            c,p,r,old,*fixed = outcome
            totals = [a+b for a,b in zip(totals,fixed,strict=True)]
            chosen,*costs,regret = measures(action,(c,p,r))
            key = action+str(int(has_p))+str(int(has_r))
            delta = [1,c,chosen,old or 0,int(sum(costs)>0),sum(costs),regret,int(chosen>c)]
            by_action[key] = [a+b for a,b in zip(by_action[key],delta,strict=True)]
            for tag,features,result in zip(("P","R"),evidence,(p,r),strict=True):
                if features is None:
                    continue
                u,v,d,a,l,_,_ = features
                changes = [1,int(result>c),int(result<c),result-c,result-chosen]
                for field,x in (("u",u),("v",v),("d",d),("a",(a>0)-(a<0)),("l",l)):
                    group = tag+field+str(x)
                    table[group] = [a+b for a,b in zip(table[group],changes,strict=True)]
    information = dict(fixed=totals,actions=dict(by_action),options=dict(table))
    return (None if arm=="uninformed" else information),dict(
        changed=changed,movable=movable,observations=sum(map(len,wave)),
        audited=sha(pack(information)))


def grid():
    mixes = (1,"x",["add",1,"x"],"w","b","c","l",["add",1,["mul",2,"l"]])
    gates = ("v",["add","v","u"],["sub","v",1],1,0,["add","v","a"])
    return [Program(dict(mix=m,gate=g)) for m in mixes for g in gates]


def average(ys):
    return sum(ys,F())/len(ys)


def controls(panel,order):
    """Use all reviewed development examples. No calibration labels."""
    library = grid()
    utility = [[average([hits(act(p,t).pair(),t[2][1]) for t in journal])
                for journal in panel] for p in library]
    fixed = [average([average([hits(t[2][0][k][:2],t[2][1]) for t in journal])
                      for journal in panel]) for k in range(4)]
    seen, leaders = [], []
    for batch in order:
        seen.extend(batch)
        scores = [average([line[i] for i in seen]) for line in utility]
        winner = scores.index(max(scores))
        leaders.append(dict(index=winner,training_mean=str(scores[winner]),
                            program=library[winner].export()))
    return dict(waves=order,leaders=leaders,ranker=fixed.index(max(fixed)),
                fixed=[str(x) for x in fixed])
