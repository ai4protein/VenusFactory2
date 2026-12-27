"""Post hoc control and donor checks. No state is carried between substitutions."""
from collections import Counter
from fractions import Fraction as Q
import json

import successor_exchange as ex
from reader import require, digest, wire, save


def report(ledger, pilot):
    after = [r for r in ledger["decisions"] if r["after"]]
    donor = Counter()
    actions = Counter()
    opportunities = Counter()
    stats = {k: [] for k in ex.CONTROLS}
    for record in after:
        name = record["path"]
        g = record["revision"]
        source = pilot["paths"][name]["path"]
        incumbent = source[g-1]
        prior = tuple(ex.gate.Outcome(*values[:3], *map(Q, values[3:]))
                      for values in (r["decisions"]["self"] for r in source[:g-1]))
        series = ledger["rounds"][g-1]["programs"]
        child = record["assignment"]
        baseline = ex.signals(tuple(map(Q, series[child]["scores"])),
                              tuple(map(Q, incumbent["offers"])))
        for control, rows in stats.items():
            offer = ex.signals(tuple(map(Q, series[control]["scores"])), baseline)
            decision = ex.vote(incumbent["incumbent"], prior, offer)
            rows.append((ex.optimum(offer), Q(record["bounds"]["perfect"]), decision.gain))
        for key, values in record["crossed"].items():
            offer = tuple(map(Q, values["offer"]))
            action, value = values["choice"], Q(values["gain"])
            actions[action] += 1
            if value > 0:
                donor[key] += 1
            opportunities["positive"] += value > 0
            opportunities["zero"] += value == 0
            opportunities["negative"] += value < 0
            opportunities["potential"] += ex.optimum(offer) > 0
            opportunities["positive_retention"] += action == "A" and value > 0
    require(sum(actions.values()) == ledger["after"]["pairings"], "missing pair")
    controls = {}
    for key, rows in stats.items():
        require(all(v <= b <= up for b,up,v in rows), "control exceeds ceiling")
        controls[key] = dict(possible=sum(b>0 for b,up,v in rows),
                             attains=sum(b==up for b,up,v in rows),
                             ceiling=str(ex.mean(b for b,up,v in rows)),
                             realized=str(ex.mean(v for b,up,v in rows)),
                             positive=sum(v>0 for b,up,v in rows),
                             negative=sum(v<0 for b,up,v in rows))
    return dict(exchange=digest(wire(ledger)), donors=dict(donor), actions=dict(actions),
                outcomes=dict(opportunities), controls=controls)


if __name__=="__main__":
    result = report(*(json.loads(ex.loop.read(ex.loop.BASE / (n+".json")))
                      for n in ("exchange","pilot")))
    save(ex.loop.BASE/"donors.json", result)
    print(result)
