"""Exhaustive vote comparison for pre-audit counts. No real scoring rows."""
from itertools import product

import library
import sample
from access import need
from procedure import ARMS, NEVER, Rule, panel, plain, votes


def grid(calibration):
    rows = [[k,s,t,0] for k,s,t in product(range(4),repeat=3)]
    return panel(dict(year=sample.TEST,rows=rows,calibration=calibration))


def path(v):
    return int(v.entry),int(v.entry and v.keep)


def effect(start,end):
    a,b = path(start),path(end)
    return b[0]-a[0],b[1]-a[1]


def evaluate(rule,test):
    cold, = votes(rule,test,cold=True)
    warm = votes(rule,test)
    need(len(cold)==64 and len(warm)==3)
    for values in (cold,*warm):
        for i in range(0,64,4):
            need(len({v.entry for v in values[i:i+4]})==1)
    return cold,warm


def changes(before,after):
    left, right = before[0],after[0]
    def count(x,y):
        joint = list(zip(x,y,strict=True))
        return dict(entry=sum(a.entry!=b.entry for a,b in joint)//4,
                    forced=sum(a.keep!=b.keep for a,b in joint),
                    path=sum(path(a)!=path(b) for a,b in joint))
    def flatten(rows):
        return tuple(v for row in rows for v in row)
    old,new = flatten(before[1]),flatten(after[1])
    return dict(cold=count(left,right),calibrated=count(old,new),
                parent_sensitive=count(left*3,old)["path"],
                current_sensitive=count(right*3,new)["path"],
                response=sum(effect(a,x)!=effect(b,y)
                             for a,b,x,y in zip(left*3,right*3,old,new,strict=True)))


def analyse(calibration,policies,ledger):
    test = grid(calibration)
    cache = {}
    def get(data):
        key = plain(data)
        if key not in cache:
            cache[key] = evaluate(Rule(data),test)
        return cache[key]
    by_id = {r["case"]:r for r in ledger}
    paths = {(p["arm"],p["line"]):p["updates"] for p in policies}
    output = []
    for arm in ARMS:
        for i in range(3):
            parent = by_id[f"writer-{i}-g0"]["rule"] or NEVER.to_data()
            for g,r in enumerate(paths[arm,i],1):
                item = by_id.get(f"writer-{i}-g{g}-{arm}")
                status = item["status"] if item else "failed_initial"
                updated = r["active"]
                output.append(dict(arm=arm,line=i,generation=g,decision=r["decision"],
                    delivery=status,active_edit=updated!=parent,submitted_edit=r["submitted"]!=parent,
                    submitted=changes(get(parent),get(r["submitted"])),
                    active=changes(get(parent),get(updated))))
                parent = updated
    need(len(output)==27)
    return output
