"""A later-batch audit of two recorded revisions. G3 remains unassessed."""
import json
import replay as r
from replay import gate, portable, independent

POLICIES=("automatic","admission","retention","whole_same","split_same","whole_later","split_later")


def delayed(method, train, writer, arm):
    gate.need(method in POLICIES and len(train)==3)
    path=[tuple(writer["g0"])]
    changed=[]
    for g in (1,2):
        old=path[-1]
        proposed=writer[f"g{g}_{arm}"]
        index=g if method.endswith("_later") else g-1
        technique=method.split("_")[0]+"_latest" if "_" in method else method
        vote=r.choose(technique,old,proposed,[train[index]],arm=="rotated")
        path.append((proposed[0] if vote.entry else old[0],proposed[1] if vote.keep else old[1]))
        changed.append([int(a!=b) for a,b in zip(path[-1],old,strict=True)])
    return path,changed


def run():
    raw=(r.DATA/"study.json").read_bytes()
    gate.need(portable.digest(raw)==r.SOURCE)
    obj=json.loads(raw)
    portable.sources(obj["sources"])
    dev=list(map(portable.restore,obj["panels"][:3]))
    writers=portable.reconstruct(dev,obj["revisions"])["trajectories"]
    train=[v[1] for v in dev]
    plans={(arm,method):[delayed(method,train,w,arm) for w in writers]
           for arm in ("linked","rotated") for method in POLICIES}
    test=portable.restore(obj["panels"][3])[1]
    report={}
    for (arm,method),runs in plans.items():
        scores=[]
        for t in range(3):
            rules=[path[t] for path,changed in runs]
            z=independent.simulate(test,rules)[0]
            scores.append([z["raw"],z["forced"]])
        changes=[edited for path,edited in runs]
        report.setdefault(arm,{})[method]=dict(scores=scores,changes=changes)
    return report


if __name__=="__main__":
    out=run()
    for name,arms in out.items():
        for key,res in arms.items():
            edits=[list(map(sum,zip(*step))) for step in zip(*res["changes"])]
            print(name,key,res["scores"],edits)
    print(portable.digest(portable.pack(out)))
