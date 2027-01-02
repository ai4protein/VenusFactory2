"""Cross-check scores by distance to the observed end of the probability scale."""
from editions import need


def consequence(last, changed):
    _,_,_,slot,pred = last
    distances = [None if p is None else abs(1000*changed-p[0]) for p in pred]
    losses = [None if d is None else d*d for d in distances]
    diff = {k:(distances[0]+d)*(distances[0]-d) for k,d in enumerate(distances) if d is not None}
    info = dict(keep=int(slot == 0),install=int(slot == 1),return_=int(slot == 2))
    info["return"] = info.pop("return_")
    info["regret"] = max(diff.values())-diff[slot]
    for j,word in ((1,"install"),(2,"return")):
        exists = j in diff
        positive = exists and diff[j] >= 1000
        negative = exists and diff[j] <= -1000
        info[f"offered_{word}"] = int(exists)
        info[f"better_{word}"] = int(positive)
        info[f"worse_{word}"] = int(negative)
        for name,condition in ((f"miss_{word}",positive and slot == 0),(f"harm_{word}",negative and slot == j)):
            info[name] = int(condition)
            info["cost_"+name] = abs(diff[j]) if condition else 0
    info["wrong_keep"] = max(info["miss_install"],info["miss_return"])
    info["cost_wrong_keep"] = max(info["cost_miss_install"],info["cost_miss_return"])
    return info,losses[slot]


def confirm(row, flag, computed):
    need(set(computed) == {"fixed",*row["programs"]})
    def distance(t):
        return (1000-t)**2 if flag else t*t
    basics = {k:distance(t) for k,t in row["fixed"].items()}
    common = {k:distance(t) for k,t in row["comparison"].items()}
    need(computed["fixed"] == {**basics,**common,"n":1,"oracle":min(common.values())})
    shared = set()
    for name,record in row["programs"].items():
        cold,hot = (record["forecasts"][field] for field in ("C","D"))
        raw = dict(n=1,C=distance(cold),D=distance(hot),A=(cold-hot)*(cold+hot-2000*flag))
        for key,chain in record["traces"].items():
            step = chain[3]
            if key in ("J","E"):
                counts,cost = consequence(step,flag)
                raw.update({key+"_"+label:count for label,count in counts.items()})
                raw[key] = cost
                if key == "J":
                    shared.add(tuple(t[0] if t else None for t in step[-1]))
            else:
                raw[key] = distance(step[4][step[3]][0])
        need(raw == computed[name],"disagreement on a score or error event")
    need(len(shared) == 1,"a reviewer changed the common menu")


def totals(table):
    """Verify relationships in a whole month, or in the reduced sample."""
    fixed = table["fixed"]
    n = fixed["n"]
    need(type(n) is int and n >= 0)
    guard = None
    for key,row in table.items():
        need(n == row["n"] and all(type(x) is int for x in row.values()))
        if key == "fixed":
            need(row["oracle"] <= min(row[v] for v in ("install","keep","back","prefix")))
            continue
        need(row["A"] == row["C"]-row["D"] and row["F"] == row["V"])
        need(row["J_regret"] == row["J"]-fixed["oracle"])
        for field in ("J","E"):
            items = {k[2:]:v for k,v in row.items() if k.startswith(field+"_")}
            need(sum(items[a] for a in ("keep","install","return")) == n)
            need(max(items["miss_install"],items["miss_return"]) <= items["wrong_keep"] <= items["keep"])
            need(items["wrong_keep"] <= items["miss_install"]+items["miss_return"])
            need(items["cost_wrong_keep"] >= 1000*items["wrong_keep"])
            need(items["cost_wrong_keep"] <= items["regret"])
            for action in ("install","return"):
                freq = items["offered_"+action]
                better,worse = items["better_"+action],items["worse_"+action]
                need(0 <= better+worse <= freq <= n)
                need(0 <= items["harm_"+action] <= min(items[action],worse))
                need(0 <= items["miss_"+action] <= min(items["keep"],better))
                for event in ("miss_"+action,"harm_"+action):
                    need(items[event]*1000 <= items["cost_"+event] <= items[event]*980100)
            if field == "J":
                comparable = {k:v for k,v in items.items() if k.startswith(("offered_","better_","worse_"))}
                if guard is None:
                    guard = comparable
                need(comparable == guard and items["offered_install"] == n)
        if key.endswith("-1"):
            need(row["D"] == row["E"] and row["J"] == row["H"])
