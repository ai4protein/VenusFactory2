"""Verify an instruction using the independent polynomial interpreter.

Only a typed array of five numerical records, four observed bits and a
separate teaching outcome enter this calculation. No manuscript is read.
"""
from collections import Counter
from hashlib import sha256
import json

from editions import need, pack, sha
import access_oracle as v
from verify_access_writer import examine, mean, moments


def digest(*data):
    return sha256(json.dumps(["edition33",*data],separators=(",",":")).encode()).hexdigest()


def view(cases):
    return [[c.base,c.rich,c.grouped,c.pooled,*c.features] for c in cases]


def predict(rows, support, recipe):
    """Replay a 4 + 1 episode without introducing dummy observations."""
    need(len(rows) == 5 and len(support) == 4)
    cold, adapted = [],[]
    for t,values in enumerate(rows):
        a,b,c,f = values[:4]
        factors = dict(zip(v.RANK,[b-a,c-a,f-a,2*a-1000,*values[4:]],strict=True))
        prior = v.bound(a+v.nearest(v.score(recipe,"rank",factors),100000))
        errors = [y*1000-z for z,y in zip(cold,support[:t],strict=True)]
        cold.append(prior)
        if not t:
            adapted.append(prior)
            continue
        same = [k for k in range(t) if (rows[k][0] >= rows[k][3]) == (a >= f)]
        context = dict(
            t=mean(errors),x=mean([errors[k] for k in same]) if same else 0,h=errors[-1],
            d=mean(list(map(abs,errors))),u=v.nearest(sum(errors),t+2),v=250*len(same),
            w=250*t,z=1000 if a >= f else -1000,i=b-prior,r=c-prior,c=2*prior-1000,
        )
        adapted.append(v.bound(prior+v.nearest(v.score(recipe,"probe",context),100000)))
    return cold,adapted,factors,context


def references(fit):
    groups = Counter((point.values[0],flag) for point,flag in fit)
    positives = sum(t for _,t in fit)
    return dict(count=len(fit),changes=positives,initial=[
        [groups[x,1],groups[x,1]+groups[x,0]] for x in range(-1000,1001,400)
    ])


def abbreviate(report):
    return {name:({k:v for k,v in value.items() if k != "moments"}
                  if name in ("common","own") else value)
            for name,value in report.items() if name not in ("examples","rank","probe")}


def ancestry(block,arm,g,registry):
    keys = []
    expected = []
    for gen in range(1,g):
        treatment = "shared" if gen == 1 else "paired" if arm == "swapped" and gen <= 3 else arm
        label = "edition33-%02d-%s-%d" % (block,treatment,gen)
        keys.append(label)
        if gen > 1 and arm != "withheld":
            expected.append(abbreviate(registry[label]))
    return keys,expected


def replay(block, arm, edits, trials):
    active = next((v0 for v0 in edits[::-1] if v0 is not None),v.ZERO)
    versions = [v.ZERO,None,None,None,None]
    history,examples,errors,adjusted,costs = [],[],[],[],[]
    tables = [[],[]]
    if not edits:
        need(trials is None)
        return None,[],[]
    versions[-len(edits):] = edits
    episodes, truth = trials
    n = len(truth)
    g = len(edits)+1
    by = int(digest("rotation",block,g),16)%(n-1)+1 if arm == "displaced" else 0
    targets = [(j+by)%n for j in range(n)]
    need(len(set(targets)) == len(episodes) == n and all((i!=t) == bool(by) for i,t in enumerate(targets)))
    for i,ep in enumerate(episodes):
        rows,seen = view(ep.cases),ep.known
        predicted = [None if rule is None else predict(rows,seen,rule)[1] for rule in versions]
        common = [list(r) for r in ep.values]
        panel = v.journey(seen,common,[active],rotation=i%4)
        live = v.journey(seen,predicted,versions)
        raw,hot,signal,memory = predict(rows,seen,active)
        history.append([v.entries(panel),v.entries(live),raw[-1],hot[-1]])
        if arm == "withheld":
            continue
        after = truth[targets[i]]
        errors.append((signal,1000*after-raw[-1]))
        adjusted.append((memory,1000*after-hot[-1]))
        for side,decisions in enumerate((panel,live)):
            (_,_,credit,action,choices),features = decisions[-1]
            entries,loss = v.credit(features,action,credit,choices,[after])
            tables[side].append((loss,action,entries,1))
            for option,values in entries.items():
                record = [side,action,option,[values[k] for k in v.CREDIT]]
                key = (-v.score(active,"select",values),digest("example",i,side,option))
                examples.append((key,[i,side,option],record))
        used = live[-1][0]
        indices = panel[-1][0][0]
        fixed = [line[4] for line in common]
        candidates = [fixed[index if index is not None else indices[0]] for index in indices]
        selected = min((v.loss(common[index][:4],seen),j) for j,index in enumerate(indices)
                       if index is not None)[1]
        all_values = fixed + [raw[-1],hot[-1],used[4][used[3]][0]] + candidates + [candidates[selected]]
        costs.append([v.loss([f],[after]) for f in all_values])
    if arm == "withheld":
        return None,history,[]
    kept = {}
    for _,pos,row in sorted(examples):
        kept.setdefault(pos[0],(pos,row))
        if len(kept) == 8:
            break
    locations, records = zip(*kept.values(),strict=True)
    report = dict(count=n,positives=sum(truth),losses=[mean(t) for t in zip(*costs,strict=True)],
                  common=examine(tables[0]),own=examine(tables[1]),examples=list(records),
                  rank=moments(errors,v.RANK,1000),probe=moments(adjusted,v.PROBE,1000))
    return report,history,list(locations)


def verify(text, details, prefix, info, block, arm, edits, old, trials):
    for program in edits:
        if program is not None:
            v.canonical(program)
    report,path,addresses = replay(block,arm,edits,trials)
    seal = dict(path=sha(pack(path)),report=sha(pack(report)),locations=addresses,history=sha(pack(old)))
    expected = dict(generation=len(edits)+1,reference=v.ZERO,fit=info,proposals=edits,
                    history=old,report=report)
    need(details == seal,"disagreement on past decisions, examples or feedback")
    need(text == prefix + "\n" + pack(expected).decode(),"different numerical packet")
    return report
