"""Disjoint development rounds, fixed supervisor, no provider and no test panel."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
PRIOR = HERE.parent/"venue-editor"
sys.path.insert(0,str(PRIOR))
import evolution as e
from agent.scientist.evidence_lab import matched_votes as m


def ensure(value,reason):
    if not value:
        raise ValueError(reason)


def read(name, digest):
    raw = (PRIOR/name).read_bytes().replace(b"\r\n",b"\n")
    ensure(sha256(raw).hexdigest()==digest,name)
    return json.loads(raw)


def wire(data):
    return json.dumps(data,sort_keys=True,allow_nan=False,separators=(",",":"))


def layout(seed):
    key = lambda label,i:e.rank(seed,"opportunity-v1",label,i)
    sources = sorted(range(1,13),key=lambda i:key("source",i))
    dates = sorted(range(360),key=lambda i:key("journal",i))
    buckets = [sources[i:j] for i,j in ((0,3),(3,6),(6,8),(8,10),(10,12))]
    return buckets,np.asarray(dates).reshape(12,5,6)


def offers(history,cohorts):
    catalog,seen,programs = {},set(),set()
    rounds = []
    excluded = dict(failed=[],duplicate=[])
    for cohort in cohorts:
        valid = []
        for p in cohort:
            group = {}
            for arm in e.ARMS:
                for record in history[f"{p}-{arm}"][1:]:
                    slot = record["slot"]
                    offer = (record["parent"],record["child"])
                    ensure(wire(group.setdefault(slot,offer))==wire(offer),"shared offer changed")
            for slot,(old,new) in sorted(group.items()):
                ensure(slot not in catalog,"source reuse")
                catalog[slot] = p
                if new is None:
                    excluded["failed"].append(slot)
                elif wire((old,new)) in seen:
                    excluded["duplicate"].append(slot)
                else:
                    seen.add(wire((old,new)))
                    programs.add(wire(new))
                    valid.append((slot,p,old,new))
        ensure(valid,"no offers")
        rounds.append(valid)
    return rounds,dict(attempts=len(catalog),excluded=excluded,
                       valid=len(seen),distinct_children=len(programs),by_round=list(map(len,rounds)))


def collect(data,order,rounds):
    ensure(len(data["blocks"])==360,"unexpected development cohort")
    ensure(sorted(order.ravel())==list(range(360)),"nonexclusive journal")
    ensure(len(rounds)==5 and order.shape==(12,5,6),"allocation shape")
    src = np.stack([e.source_rows(data,k) for k in e.PARENTS])
    offsets = np.cumsum([0,*data["blocks"]])
    ballots,final,trace = [],{},{}
    for g,bank in enumerate(rounds):
        index = order[:,g].ravel()
        groups = [data["blocks"][j] for j in index]
        ids = np.concatenate([np.arange(offsets[j],offsets[j+1]) for j in index])
        x = src[:,ids]
        for slot,origin,old,new in bank:
            delta = e.s.apply(new,x)[3]-e.s.apply(old,x)[3]
            by_journal = e.journals(delta/4.,groups).mean(axis=0)
            values = np.rint(by_journal).astype(np.int64).reshape(12,6)
            for p,items in enumerate(values.tolist(),1):
                key = f"{p}:{slot}"
                ensure(key not in final,"repeated task")
                ballots.append(m.vote(key,{"fixed":e.s.DEFAULT},items[:2],items[2:4]))
                final[key] = items[4:]
                trace[key] = (p,g+1,origin)
    decisions = m.release(ballots,final)
    out = []
    for row in ballots:
        p,g,supplier = trace[row.key]
        result = decisions[row.key]["fixed"]
        c = sum(final[row.key])
        sign = int(c>0)-int(c<0)
        out.append((p,g,supplier,row.key.split(":",1)[1],result["action"],sign,result["wrong"]))
    return out


def summarize(records):
    report = {}
    for k in "RWA":
        subset = [r for r in records if r[4]==k]
        mistakes = [r for r in subset if r[-1]]
        pairs = {(p,g) for p,g,*_ in mistakes}
        recurring = {(p,g) for p,g in pairs if (p,g+1) in pairs}
        distinct = {p for p,g in recurring}
        sources = {label:len({r[2] for r in subset if r[-2]==sign})
                   for label,sign in (("benefit",1),("harm",-1))}
        report[k] = dict(choices=len(subset),terminal_errors=len(mistakes),
                         ties=sum(r[-2]==0 for r in subset),sign_sources=sources,
                         error_proposals=len({r[3] for r in mistakes}),
                         by_round=[sum(r[1]==g for r in mistakes) for g in range(1,6)],
                         repeated_pairs=len(recurring),sequences=len(distinct),
                         sequence_ids=sorted(distinct),eligible=min(len(distinct),*sources.values())>=6)
    return report


def measure():
    seal = read("sealed.json","0e9ff4f18da7895f67ad2c32e12c35c397954f3974e30af9fa9eb975f580d401")
    registration = read("registration.json",seal["registration.json"])
    history = read("ledger.json",seal["ledger.json"])["history"]
    data = read("development.json",registration["sources"]["docs/rsi/venue-editor/development.json"])
    cohorts,order = layout(registration["seed"])
    rounds,receipt = offers(history,cohorts)
    records = collect(data,order,rounds)
    result = summarize(records)
    sensitivity = {str(i):summarize([r for r in records if r[2]!=i]) for i in range(1,13)}
    return dict(development_only=True,source_cohorts=cohorts,offers=receipt,journals=int(order.size),
                decisions=len(records),decision_hash=sha256(wire(records).encode()).hexdigest(),
                support=result,adequate=all(v["eligible"] for v in result.values()),
                leave_source_out=sensitivity)


if __name__=="__main__":
    print(json.dumps(measure(),sort_keys=True,indent=2,allow_nan=False))
