"""Common-offer transfer to independent episodes. No retrieval or generation in replay."""
from collections import Counter
from fractions import Fraction as Q
import json
import sys

import exposure
import outcomes
import revision
import support
import transfer_contrasts
from reader import BASE, PRIVATE, digest, require, save, wire
from learning import State

POLICIES = ("fixed","joint","last","refuse","withdraw","accept")
STEPS = (1,3,5)


def historical(policy, episode):
    state = State(policy)
    rows = []
    for wave in episode:
        gate = state.begin(tuple(x[:2] for x in wave))
        trial = gate.trial(tuple(x[2] for x in wave))
        for i,(_,_,b,c) in enumerate(wave):
            obs = exposure.Outcome(gate.means[i]>0,gate.admit[i],trial.forced[i],b,c)
            require(obs.action==trial.actions[i],"baseline action")
            rows.append(obs)
        state = trial.finish(tuple(x[3] for x in wave))
    return rows


def revised(program,episode,rotate):
    history = ()
    rows = []
    across = differences = 0
    for wave in episode:
        truth,seen,events = exposure.wave(program,history,wave,rotate)
        rows.extend(truth)
        history += seen
        differences += sum(e["changed"] for e in events)
        across += sum(e["across"] for e in events)
    return rows,dict(changed=differences,across=across)


def summary(rows):
    require(len(rows)==20,"episode shape")
    costs = tuple(sum(x.costs(True)[i] for x in rows[4:]) for i in range(4))
    total = sum(x.gain for x in rows[4:])
    oracle = sum(max(Q(),x.b,x.b+x.c) for x in rows[4:])/2
    require(total+sum(costs)==oracle,"counterfactual accounting")
    return dict(actions="".join(x.action for x in rows),
                forced="".join(str(int(x.continuation)) for x in rows),
                costs=list(map(str,costs)),mean=str(total/16),
                waves=[str(sum(x.gain for x in rows[i:i+4])/4) for i in range(0,20,4)])


def mechanism(a,b):
    """Operational switches and one-stage payoff changes, ignoring the shared start."""
    counts = Counter(dict(entry=0, entry_nonzero=0, forced=0, keep=0, keep_nonzero=0,
                          action=0, payoff=0))
    changes = dict(entry=Q(),keep=Q())
    for x,y in zip(a[4:],b[4:],strict=True):
        require((x.b,x.c)==(y.b,y.c),"different cases")
        counts["action"] += x.action!=y.action
        counts["payoff"] += x.gain!=y.gain
        counts["forced"] += x.continuation!=y.continuation
        if x.tried!=y.tried:
            counts["entry"] += 1
            counts["entry_nonzero"] += x.gain!=y.gain
            changes["entry"] += x.gain-y.gain
        elif x.tried and x.continuation!=y.continuation:
            counts["keep"] += 1
            counts["keep_nonzero"] += x.c!=0
            changes["keep"] += x.gain-y.gain
    require(counts["entry"]+counts["keep"]==counts["action"] and
            sum(changes.values())==sum(x.gain-y.gain for x,y in zip(a[4:],b[4:],strict=True)),
            "action changes")
    return dict(**counts,sums={k:str(v) for k,v in changes.items()})


def programs(paths):
    return {f"{p}-{branch}-r{g}": paths[f"{p}-{branch}"][g-1]["installed"]
            for p in range(3) for branch in revision.BRANCH for g in STEPS}


def panel(trees,episode):
    rows = {policy:historical(policy,episode) for policy in POLICIES}
    transfers = {}
    orders = {}
    for key,tree in trees.items():
        for rotate,code in enumerate(("matched","rotated")):
            k = key+"-"+code
            rows[k],transfers[k] = revised(tree,episode,bool(rotate))
            require(rows[k][:4]==rows["fixed"][:4],"premature exposure")
        if "last" in wire(tree).decode():
            orders[key] = support.audit(episode,tree)["all"]["order"]
    arms = {k:summary(x) for k,x in rows.items()}
    changes = {}
    for p in range(3):
        label = f"{p}-carry-r5-"
        for ref in ("fixed","joint",f"{p}-carry-r3-matched",label+"rotated"):
            changes[f"{p}-vs-{ref}"] = mechanism(rows[label+"matched"],rows[ref])
    bound = support.audit(episode)
    return dict(policies=arms,attribution=transfers,order=orders,switches=changes,
                possible=bound["all"],by_wave=bound["by_generation"])


def evaluate(paths,episodes):
    if not episodes:
        return dict(episodes=[],insufficient=True,encouraging=False)
    trees = programs(paths)
    result = [panel(trees,episode) for episode in episodes]
    scores = [{k:Q(v["mean"]) for k,v in x["policies"].items()} for x in result]
    info = transfer_contrasts.compare(scores)
    return dict(episodes=result,insufficient=False,comparisons=info,encouraging=info["encouraging"])


def freeze():
    """Requires local protected features and the complete retrieval receipts."""
    import audit_episodes
    import audit_library
    import competence
    import episodes
    import library

    raw = (PRIVATE/"library.json").read_bytes()
    report = json.loads((BASE/"library.json").read_bytes())
    require(digest(raw)==report["source"] and
            report["pairs"]==json.loads((BASE/"screen.json").read_bytes())["pairs"],"library provenance")
    rows = json.loads(raw)
    require(wire(dict(library.analyze(rows),pairs=report["pairs"]))==wire(report),"library replay")
    fit = competence.fit([r for r in rows if r["year"]==2019])
    audit_library.verify(rows,report,fit)
    episodes_in,stats = episodes.build(rows,report["selected"])
    audit_episodes.verify(rows,report["selected"],episodes_in)
    data = [[[[str(v) for v in offer] for offer in w] for w in episode] for episode in episodes_in]
    sizes = stats.get("batch_sizes",[])
    def flatten(x):
        if isinstance(x,(tuple,list)):
            return [i for y in x for i in flatten(y)]
        return [x]
    small = bool(data) and min(flatten(sizes),default=0)<5
    file = "transfer_offers.json"
    receipt = dict(library=digest(wire(report)),stats=stats,offer_digest=digest(wire(data)),
                   published=not small)
    save((PRIVATE if small else BASE)/file,data)
    save(BASE/"transfer_design.json",receipt)
    print("Episodes",len(data),"shared batches",not small)


def main():
    meta = json.loads((BASE/"transfer_design.json").read_bytes())
    require(meta["library"]==digest(wire(json.loads((BASE/"library.json").read_bytes()))),
            "changed experiment")
    data = json.loads(((BASE if meta["published"] else PRIVATE)/"transfer_offers.json").read_bytes())
    require(digest(wire(data))==meta["offer_digest"],"changed offers")
    inputs = tuple(tuple(tuple(tuple(map(Q,row)) for row in w) for w in group) for group in data)
    report = json.loads((BASE/"revisions.json").read_bytes())
    outcomes.check_public(report)
    output = evaluate(report["paths"],inputs)
    import check_transfer
    print("Independent replay",check_transfer.verify(report["paths"],inputs,output))
    output.update(design=digest(wire(meta)),policies=digest(wire(report)))
    save(BASE/"transfer_results.json",output)
    print("Episodes",len(inputs),"encouraging",output["encouraging"])


if __name__=="__main__":
    require(sys.argv[1:] in ([],["--freeze"]),"unknown command")
    if "--freeze" in sys.argv:
        freeze()
    else:
        main()
