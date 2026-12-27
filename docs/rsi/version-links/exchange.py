"""Post hoc exchange of the entry and continuation expressions on identical episodes."""
from fractions import Fraction as Q
import json

from reader import BASE, digest, require, save, wire
import transfer


def square(episodes, paths, a, b):
    scores,actions = {},{}
    for left in (a,b):
        for right in (a,b):
            cells,steps = [],[]
            for ep in episodes:
                values = []
                for p in range(3):
                    family = paths[f"{p}-carry"]
                    rule = {k:family[g-1]["installed"][k] for k,g in (("entry",left),("keep",right))}
                    # Each hybrid accumulates its own history from the beginning.
                    rows,info = transfer.revised(rule,ep,False)
                    require(info==dict(changed=0,across=0),"incorrect attribution")
                    values.append(sum(x.gain for x in rows[4:])/16)
                    steps.extend(x.action for x in rows[4:])
                cells.append(values)
            label = str(left)+str(right)
            scores[label] = cells
            actions[label] = "".join(steps)

    def flatten(key):
        return [x for row in scores[key] for x in row]
    old,new,e,k = [str(u)+str(v) for u,v in ((a,a),(b,b),(b,a),(a,b))]
    entry,keep = [],[]
    for x,y,z,w in zip(*(flatten(key) for key in (old,new,e,k)),strict=True):
        entry.append(((z-x)+(y-w))/2)
        keep.append(((w-x)+(y-z))/2)
        require(entry[-1]+keep[-1]==y-x,"additivity")

    def summary(values):
        return dict(mean=str(sum(values)/len(values)),
                    episodes=[str(sum(values[i:i+3])/3) for i in range(0,len(values),3)],
                    sequences=[str(sum(values[i::3])/len(episodes)) for i in range(3)])

    return dict(means={name:summary(flatten(name)) for name in scores},
                entry=summary(entry),keep=summary(keep),
                distinct_actions={name:sum(i!=j for i,j in zip(sequence,actions[old],strict=True))
                                  for name,sequence in actions.items()})


def run():
    def read(name):
        return json.loads((BASE/name).read_bytes())
    policies,raw = read("revisions.json"),read("transfer_offers.json")
    results,design = read("transfer_results.json"),read("transfer_design.json")
    require(digest(wire(policies))==results["policies"] and digest(wire(raw))==design["offer_digest"]
            and digest(wire(design))==results["design"],"binding")
    episodes = tuple(tuple(tuple(tuple(map(Q,offer)) for offer in wave) for wave in episode)
                     for episode in raw)
    require(episodes,"no episodes")
    report = {}
    for a,b in [(1,3),(3,5)]:
        row = square(episodes,policies["paths"],a,b)
        report[f"r{b}-r{a}"] = row
        for g in (a,b):
            key = f"{g}{g}"
            baseline = [sum(Q(x["policies"][f"{i}-carry-r{g}-matched"]["mean"])
                            for i in range(3))/3 for x in results["episodes"]]
            require(row["means"][key]["episodes"]==list(map(str,baseline)),"episode disagreement")
        print(a,b,{key:round(float(Q(x["mean"])),7) for key,x in row["means"].items()},
              [round(float(Q(row[k]["mean"])),7) for k in ("entry","keep")],row["distinct_actions"])
    save(BASE/"exchange.json",dict(rows=report,transfer=digest(wire(results))))


if __name__=="__main__":
    run()
