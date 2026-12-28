"""Post hoc loss accounting. Raw observations are held constant in every pair."""
from collections import Counter

import library
from access import need
from independent import ARMS, _evaluate, _milli, _row


def category(old,new):
    if old[2]!=new[2]:
        return "opened" if new[2] else "declined"
    if old[3]!=new[3]:
        return "retained" if new[3] else "restored"
    return "unused_vote" if old[4]!=new[4] else "unchanged"


def summarize(cells):
    counts = Counter()
    gains = Counter()
    changed = set()
    for i,old,new in cells:
        code = category(old,new)
        delta = old[0]-new[0]
        if code in ("unchanged","unused_vote"):
            need(delta==0)
        else:
            changed.add(i)
        counts[code] += 1
        counts["improved"] += int(delta>0)
        counts["worsened"] += int(delta<0)
        gains[code] += delta
    counts["exposures"] = len(cells)
    counts["distinct_journals_changed"] = len(changed)
    net = sum(gains.values())
    return dict(n=dict(counts),effect=_milli(net,len(cells)),
                contributions={k:_milli(v,len(cells)) for k,v in gains.items()})


def compare(test,policies,ledger,results):
    rows = [_row(r) for r in test["rows"]]
    memory = [_row(r) for r in test["calibration"]]
    support = [memory[j:j+4] for j in range(0,12,4)]
    paths = {(v["arm"],v["line"]):v["updates"] for v in policies}
    first = [v["rule"] or dict(entry=0,keep=0) for v in ledger[:3]]
    analysis = {}
    for arm in ARMS:
        stats = {}
        for label,g,mode in (("calibration",3,"cold"),("third",2,"warm"),("since_start",0,"warm")):
            cells = {}
            for w in range(3):
                chain = paths[arm,w]
                candidate = chain[-1]["active"]
                comparator = chain[g-1]["active"] if g else first[w]
                for j,examples in enumerate(support):
                    prior = _evaluate(comparator,examples if mode=="warm" else (),rows,False)
                    current = _evaluate(candidate,examples,rows,False)
                    cells[w,j] = [(i,a,b) for i,(a,b) in enumerate(zip(prior,current,strict=True))]
            total = summarize([pair for group in cells.values() for pair in group])
            target = results["profiles"][arm]
            need(abs(total["effect"]-(target[g][mode]["loss"]-target[-1]["warm"]["loss"]))<=2e-8)
            record = dict(pooled=total)
            for pos,key in enumerate(("by_writer","by_support")):
                record[key] = [summarize([r for k,v in cells.items() if k[pos]==i for r in v])
                               for i in range(3)]
            stats[label] = record
        analysis[arm] = stats
    return analysis


def probe(test,policies,ledger):
    """Explore why the calibrated G3 admission differs from its cold version.

    Diagnostic only. Evaluate all 12 within-group omissions in the original
    order, holding the programs and scoring rows fixed. Never refit a rule.
    """
    rows = [_row(r) for r in test["rows"]]
    supports = [_row(r) for r in test["calibration"]]
    initial = [r["rule"] for r in ledger[:3]]
    result = []
    for track in policies:
        program = track["updates"][-1]["active"]
        arm,i = track["arm"],track["line"]
        cold = list(_evaluate(program,(),rows,False))
        detail = []
        for j in range(3):
            examples = supports[j*4:j*4+4]
            warm = list(_evaluate(program,examples,rows,False))
            openings = Counter()
            for row,old,new in zip(test["rows"],cold,warm,strict=True):
                if category(old,new)=="opened":
                    openings[",".join(map(str,row[:2]))] += 1
            deletions = []
            for b in range(4):
                reduced = examples[:b]+examples[b+1:]
                outcomes = _evaluate(program,reduced,rows,False)
                effects = summarize([(k,x,y) for k,(x,y) in
                                     enumerate(zip(warm,outcomes,strict=True))])
                deletions.append(dict(omitted=b+1,gain=effects["effect"],
                    opened=effects["n"].get("opened",0),declined=effects["n"].get("declined",0),
                    changed=effects["n"]["distinct_journals_changed"]))
            detail.append(dict(support=j+1,new_entries=dict(openings),deletions=deletions))
        result.append(dict(arm=arm,line=i,comparison=detail,
            same_entry=program["entry"]==initial[i]["entry"],
            same_keep=program["keep"]==initial[i]["keep"]))
    return result
