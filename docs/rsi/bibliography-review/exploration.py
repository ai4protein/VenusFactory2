"""Post-G1 development diagnostics. Not used in any writer or main comparison."""
from pathlib import Path
import sys

import decisions
import episodes as e
import evaluation
import features
import learning as l
import trajectory as tr
import writing as w
from tally import ROOT, digest, wire, need, protect

COSTS = ("miss","harm","back","late")
LOCK = "e509d9f902575504eef2b1718136ff6d486e13ce038e1f1eecbb4324cba88036"


def crop(panel,k,offset):
    _,width,_ = e.blocks(panel)
    need(type(k) is int and type(offset) is int and 1<=k<=width and 0<=offset<width,"slice")
    return [[b[(offset+j)%width] for j in range(k)] for b in panel]


def circular(panel,states,submitted,g,actual):
    _,width,_ = e.blocks(panel)
    variants = []
    for k in range(1,width+1):
        for index in range(width if k<width else 1):
            group = crop(panel,k,index)
            _,rows,paths = e.step(states,submitted,g,panel=group)
            if k==width:
                need(wire(paths)==wire(actual["paths"]) and wire(rows)==wire(actual["decisions"]),
                     "complete block discrepancy")
            measures = {}
            for a in w.ARMS[:1] if g==1 else w.ARMS:
                high,low = [],[]
                for row,parent in zip(rows[a],actual["decisions"][a],strict=True):
                    need(row["parent"]==parent["parent"] and row["program"]==parent["program"],"pair")
                    if row["upper"] is not None:
                        need(row["upper"]["cuts"]==parent["upper"]["cuts"],"upper rule")
                    high.append(row["upper"])
                    if row["program"] is not None:
                        low.extend(paths[l.fingerprint(row["program"])])
                measures[a] = dict(upper=decisions.summarize(high),lower=decisions.summarize(low),
                                   outcomes=high)
            variants.append(dict(width=k,index=index,metrics=measures))
    return variants


def replace(node,remove):
    if type(node) is list:
        return [node[0],*(replace(arg,remove) for arg in node[1:])]
    return 0 if node in remove else node


def dependency(p,panel,before):
    original = p["update"]
    combined = replace(original,COSTS)
    without = dict(p,update=combined)
    present = {k:replace(original,(k,))!=original for k in COSTS}
    impact = {}
    # A historical rank change is driven only by earlier completed offers.
    actual_history = []
    book = e.Ledger(prior=l.policy(p))
    for k in (*COSTS,"all"):
        impact[k] = 0
    for j,r in enumerate(before):
        original_weights = l.weights(p,actual_history)
        need(list(original_weights)==r["weights"],"recorded weights")
        for k in impact:
            if k!="all" and not present[k]:
                continue
            removed = without if k=="all" else dict(p,update=replace(original,(k,)))
            impact[k] += int(original_weights!=l.weights(removed,actual_history))
        tag = e.Comparison(e.key("observed",j),e.key("control"),e.key("candidate"))
        book,item = e.episode(book,tag,r["prefix"])
        need(r["costs"]==list(item.losses.values()),"observed loss history")
        actual_history.append((tuple(r["solo"]),item))

    after = e.lower(panel,without) if original!=combined else before
    changed_sets = changed_hits = changed_votes = changed_stops = 0
    for j,(base,ablated) in enumerate(zip(before,after,strict=True)):
        changed_votes += sum(b!=c for b,c in zip(base["votes"],ablated["votes"],strict=True))
        changed_stops += int(base["action"]!=ablated["action"])
        if base["weights"]==ablated["weights"]:
            continue
        for batch in panel[j*4:j*4+4]:
            for q in batch:
                def recommendation(row):
                    scores = l.scores(q.x,row["weights"],p["pairs"])
                    rank = features.take(scores)
                    return set(rank),int(q.target[list(rank)].sum())
                a,h = recommendation(base)
                b,v = recommendation(ablated)
                changed_sets += int(a!=b)
                changed_hits += int(h!=v)
    result = dict(present=present,changed_weights=impact,changed_sets=changed_sets,changed_hits=changed_hits,
                  changed_votes=changed_votes,changed_stops=changed_stops,
                  after=decisions.path_report(after),before=decisions.path_report(before))
    return result,after


def ablate(panel,states,submitted,g,actual):
    methods = {l.fingerprint(l.START):l.START}
    for a,lines in states.items():
        for (_,installed),p in zip(lines,submitted[a],strict=True):
            methods[l.fingerprint(installed)] = installed
            if p is not None:
                methods[l.fingerprint(p)] = p
    stats,paths = {},{}
    for k,path in actual["paths"].items():
        stats[k],paths[k] = dependency(methods[k],panel,path)
    # Each year starts from the same previously accepted upper history.
    # Alter both lower paths, retaining program identities for the comparison.
    _,rows,_ = e.step(states,submitted,g,paths=paths)
    changes = {}
    for a in w.ARMS[:1] if g==1 else w.ARMS:
        changes[a] = []
        for before,after in zip(actual["decisions"][a],rows[a],strict=True):
            previous,next_vote = before["upper"],after["upper"]
            need((previous is None)==(next_vote is None),"offered status")
            if previous is not None:
                need(previous["cuts"]==next_vote["cuts"],"different thresholds")
            changes[a].append(dict(before=previous,after=next_vote))
    return dict(methods=stats,decisions=changes)


def run(vault,g,kind):
    need(digest((ROOT/"EXPLORATORY.md").read_bytes())==LOCK and kind in ("size","cost"),"plan")
    tr.accepted(vault,g)
    tr.advance(vault,g)
    states,_,_,calls = tr.advance(vault,g-1,next_live=False)
    gate = tr.permissions(vault,g)
    record = tr.data(tr.snapshot(vault,g),None)
    fitted = record["fitted"]
    sample = evaluation.examples(vault,record["panel"],gate)
    panel,summary = evaluation.panel(sample,fitted["slopes"],fitted["reference"])
    need(summary==record["blocks"],"changed questions")
    method = circular if kind=="size" else ablate
    result = method(panel,states,w.submissions(calls),g,record)
    blob = wire(dict(plan=LOCK,record=digest(wire(record)),kind=kind,results=result))
    protect(vault/f"explore-{kind}-{g}.json",blob)
    return digest(blob)


if __name__=="__main__":
    need(len(sys.argv)==4 and sys.argv[2] in ("1","2","3","4","5"),"arguments")
    print(run(Path(sys.argv[1]),int(sys.argv[2]),sys.argv[3]))
