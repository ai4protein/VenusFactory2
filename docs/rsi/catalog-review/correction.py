"""Shadow corrections to fixed-parent rulings. Never called by the primary run."""
from collections import Counter
from fractions import Fraction as Q

from access import need, pack, sha
from procedure import ARMS, Rule, Series, NEVER, panel, returns, votes
from agent.scientist.evidence_lab.approval_learning import Case, History
from agent.scientist.evidence_lab.paired_review import (
    COMBINATIONS, Evidence, _select_evidence, combine,
)

METHODS = ("original", "margin", "type", "full", "shifted")


class Ballots:
    """No target updates memory. A deletion can therefore reuse all other votes."""

    def __init__(self, data):
        self.panel = panel(data)
        self.groups = data["groups"]
        self.cache = {}
        need(len(self.groups)==len(self.panel.targets) and len(set(self.groups))>=2)

    def means(self, rule, drop=None):
        if rule not in self.cache:
            self.cache[rule] = [
                [returns(v,t) for v,t in zip(group,self.panel.targets,strict=True)]
                for group in votes(rule,self.panel)]
        use = [i for i,c in enumerate(self.groups) if c!=drop]
        path, forced = [], []
        for results in self.cache[rule]:
            path.append(sum(results[i][0] for i in use)/len(use))
            forced.append(sum(results[i][1] for i in use)/len(use))
        return tuple(path),tuple(forced)

    def gap(self, baseline, alternative):
        a, b = self.means(baseline)[0],self.means(alternative)[0]
        return (sum(b)-sum(a))/len(a)


def choose(start, offer, panels, drop):
    def score(mask):
        payoff, forced = [], []
        for p in panels:
            x,y = p.means(combine(start,offer,mask),drop if p is panels[-1] else None)
            payoff.extend(x)
            forced.extend(y)
        return Evidence(mask,tuple(payoff),tuple(forced))
    n = sum(len(p.groups) for p in panels)-panels[-1].groups.count(drop)
    mask = _select_evidence(tuple(map(score,COMBINATIONS)),n).selected
    return combine(start,offer,mask)


def installed(parent, offer, approvals, drop=None):
    need(len(approvals)==len(parent.reviews)+1)
    if parent.previous is not None:
        restored = choose(parent.active,parent.previous,approvals[parent.installed:],drop)
        if restored!=parent.active:
            return restored
    return choose(parent.active,offer,approvals[-1:],drop)


def prepare(parent, train, approvals, log, valid, key):
    last = approvals[-1]
    submitted, active = Rule(log["submitted"]), Rule(log["active"])
    current = parent.submit(submitted,train).resolve(last.panel)
    event = current.receipts[-1]
    need(event.approved==active and event.decision==log["decision"])
    need(installed(parent,submitted,approvals)==active)
    if event.decision=="reject" and (not valid or parent.active==submitted):
        return current,None,"repeat" if valid else "unavailable"
    alternative = submitted if event.decision=="reject" else parent.active
    need(alternative!=active)
    groups = sorted(set(last.groups))
    flips = sum(installed(parent,submitted,approvals,c)!=active for c in groups)
    x = Case(key,event.decision,last.gap(active,alternative),Q(flips,len(groups)))
    return current,(x,active,alternative),None


def report(predictions, gains):
    use = [v>0 for v in predictions]
    taken = [x for x,a in zip(gains,use,strict=True) if a]
    return dict(overrides=len(taken),helpful=sum(x>0 for x in taken),
                harmful=sum(x<0 for x in taken),ties=sum(x==0 for x in taken),
                missed=sum(x>0 for x in gains)-sum(x>0 for x in taken),
                gain=round(float(1000*sum(taken)/len(use)),8) if use else None)


def close(history, prior, year, prepared, follow):
    cases = tuple(row[0] for row in prepared)
    lock = history.lock(year,cases)
    predictions = {k:[p[k] for p in lock.predictions] for k in METHODS}
    if prior is not None:
        frozen = prior.lock(year,cases)
        predictions["after_one"] = [v["full"] for v in frozen.predictions]
    features = [dict(key=x.key,kind=x.decision,margin=str(x.margin),fragility=str(x.fragility),
                     scores={k:str(v[i]) for k,v in predictions.items()}) for i,x in enumerate(cases)]
    digest = sha(pack(features))
    # Follow-up data first enter the computation after all three decisions are fixed.
    future = Ballots(follow())
    need(future.panel.period>year)
    gains = tuple(future.gap(a,b) for _,a,b in prepared)
    updated = lock.close(future.panel.period,gains)
    def disagree(other):
        return sum((x>0)!=(y>0) for x,y in zip(predictions["full"],predictions[other],strict=True))
    counts = Counter(x.decision for x,d in zip(cases,gains,strict=True) if d>0)
    result = dict(year=year,follow=future.panel.period,n=len(cases),predictions=features,
                  digest=digest,gains=list(map(str,gains)),potential=dict(counts),
                  different={k:disagree(k) for k in predictions},
                  methods={k:report(v,gains) for k,v in predictions.items()})
    return updated,result

def analyse(release, policies, requests):
    ledger = {r["case"]:r for r in requests}
    paths = {(x["arm"],x["line"]):x["updates"] for x in policies}
    report = {}
    for arm in ARMS:
        starts = [ledger[f"writer-{i}-g0"]["rule"] for i in range(3)]
        parents = [Series(Rule(data) if data else NEVER) for data in starts]
        history, first, approval, results = History(),None,[],[]
        for j in range(3):
            train = panel(release(2*j))
            approval.append(Ballots(release(2*j+1)))
            year = approval[-1].panel.period
            cases, excluded = [], Counter()
            for i,parent in enumerate(parents):
                name = f"writer-{i}-g{j+1}-{arm}"
                valid = ledger.get(name,{}).get("status")=="valid"
                parents[i],case,reason = prepare(parent,train,approval,paths[arm,i][j],valid,name)
                if case:
                    cases.append(case)
                else:
                    excluded[reason] += 1
            history, r = close(history,first if j==2 else None,year,cases,lambda:release(2*j+2))
            if j==0:
                first = history
            r["excluded"] = dict(excluded)
            need(r["n"]+sum(excluded.values())==3)
            results.append(r)
        report[arm] = results
    return report
