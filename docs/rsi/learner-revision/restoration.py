"""Compare decisions after installation in the fixed and sequential replays."""
from collections import Counter
from fractions import Fraction as Q
import json
import sys

import operator_pilot as op
import operator_rules as core
import refit as f
from reader import save,wire,digest
from refit import require,mean
sys.path.insert(0,str(f.HERE.parents[2]/"src"))
from agent.scientist.evidence_lab.revision_monitor import Monitor,POLICIES

MODES = ("matched","sequential")
FIELDS = (*core.MODELS,"both")


class Groups:
    """Share immutable task data only. All lower histories start empty."""
    def __init__(self):
        self.bank = core.build(range(50))
        self.cache = {}

    def trace(self,program,start,n):
        key = digest(wire(program)),start,n
        if key not in self.cache:
            batch = {m:data[start:start+n] for m,data in self.bank.items()}
            self.cache[key] = core.play(program,batch)
        return self.cache[key]

    def outcomes(self,program,index):
        trace = self.trace(program,index,1)
        r = {m:Q(trace["steps"][m][0]["gain"]) for m in core.MODELS}
        r["both"] = mean(r.values())
        return r

    def vote(self,program,proposal,g,previous):
        if proposal is None:
            return "F",previous
        paired = [self.trace(p,8*g,8) for p in (program,proposal)]
        row, = core.decide(program,previous,(core.comparison(*paired),))
        return row.action,previous+(row,)


def simulate(groups,path,slots,policy,mode,independent=None):
    current = core.START
    history,monitor = (),Monitor(policy)
    result = []
    for g,row in enumerate(path):
        parent = row["incumbent"] if mode=="matched" else current
        candidate = slots[row["slot"]]["program"]
        proposed = candidate if candidate is not None else parent
        action,history = groups.vote(parent,candidate,g,history)
        if mode=="matched" or policy=="never":
            require(parent==row["incumbent"] and action==row["action"],"original trajectory")
        def measure(k):
            prev = groups.outcomes(parent,k)
            new = groups.outcomes(proposed,k)
            return prev,new,{m:new[m]-prev[m] for m in FIELDS}
        start = 40+2*g
        _,_,m = measure(start)
        # Compare numerical trees by structure. Equal JSON numbers count as the same.
        base = digest(wire(parent))
        revision = None if candidate is None else base if candidate==parent else digest(wire(candidate))
        vote = monitor.review(base,revision,action,m["both"])
        install = action=="A" and vote.distinct
        keep = install and not vote.restore
        current = proposed if keep else parent
        require(vote.active==digest(wire(current)),"active version mismatch")
        prev,new,d = measure(start+1)
        level = new if keep else prev
        monitor = vote.finish(d["both"])
        if independent is not None:
            require(independent[g]==dict(action=action,parent=parent,active=current,
                    restore=vote.restore,monitor=m["both"],audit=d["both"],
                    level=tuple(level[j] for j in core.MODELS)), "separate follow-up")
        result.append(dict(slot=row["slot"],parent=base,proposal=revision,action=action,
                           different=vote.distinct,installed=install,active=vote.active,
                           support=vote.support,evidence=str(vote.evidence),
                           restore=vote.restore,restored=vote.restored,
                           benefit={k:dict(m=str(m[k]),d=str(d[k]),level=str(level[k]),
                                   regret=str(max(Q(),d[k])-(not vote.restore)*d[k]))
                                   for k in FIELDS}))
    return result


def summary(rows):
    result = dict(count=len(rows),eligible=sum(t["different"] for t in rows),
                  installed=sum(t["installed"] for t in rows),restored=sum(t["restored"] for t in rows))
    for key in FIELDS:
        r = dict(level=str(mean(Q(row["benefit"][key]["level"]) for row in rows)))
        for name in ("different","installed"):
            total = Counter()
            for row in rows:
                if not row[name]:
                    continue
                d = Q(row["benefit"][key]["d"])
                m = Q(row["benefit"]["both"]["m"])
                total["positive"] += d>0
                total["negative"] += d<0
                total["rollback"] += row["restore"]
                total["did_not_restore"] += not row["restore"] and d<0
                total["wrong_restore"] += row["restore"] and d>0
                total["has_prior"] += row["support"]>0
                total["changed"] += row["restore"]!=(m<0)
                total["effect"] += ((m<0)-row["restore"])*d
                total["regret"] += Q(row["benefit"][key]["regret"])
            r[name] = {k:str(v) if type(v) is Q else v for k,v in total.items()}
        result[key] = r
    return result


def replay(report,proof=None):
    require(not report["stopped"],"missing paths")
    groups = Groups()
    trials,totals = {},{}
    for mode in MODES:
        trials[mode] = {}
        totals[mode] = {}
        for policy in POLICIES:
            paths = trials[mode][policy] = {}
            for name,path in report["paths"].items():
                ref = proof[mode][policy][name] if proof is not None else None
                paths[name] = simulate(groups,path,report["slots"],policy,mode,ref)
            by_arm = totals[mode][policy] = {}
            for arm in op.ARMS:
                rows = [paths[f"{i}-{arm}"] for i in op.SEQS]
                by_arm[arm] = {k:summary([r[j] for r in rows for j in group])
                               for k,group in (("all",range(5)),("early",(1,2)),("late",(3,4)))}
    return dict(plan=digest(f.read(f.HERE/"RESTORATION.md")),source=digest(wire(report)),
                trials=trials,totals=totals)


if __name__=="__main__":
    import audit_restore
    data = json.loads(f.read(op.DONE))
    result = replay(data,audit_restore.audit(data))
    save(f.HERE/"restoration.json",result)
    print("Restoration checked under both designs and all policies.")
