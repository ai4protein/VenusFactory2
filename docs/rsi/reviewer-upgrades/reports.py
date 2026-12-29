"""Historical reports for the writer. A decision path only sees masked inputs."""
from collections import Counter, defaultdict

from folds import AUDIT, SHRUNK, DEN, need, read_cases
from gate_screen import cost, sources
from pathways import Panel, select, trajectory


def summarize(rows, unit):
    """Each row gives the choice, three legal costs (None if absent), and G0 loss."""
    scale = 10000/(unit * len(rows))
    out = {name: [0]*3 for name in ("chosen", "errors", "cost", "wins", "available")}
    loss = orig = regret = change = 0
    for k, values, initial in rows:
        y = values[k]
        eligible = [v for v in values if v is not None]
        best = min(eligible)
        penalty = y-best if k == 0 else max(0, y-values[0])
        out["chosen"][k] += 1
        out["errors"][k] += int(penalty > 0)
        out["cost"][k] += penalty
        for i, v in enumerate(values):
            if v is not None:
                out["available"][i] += 1
                out["wins"][i] += int(v == best and eligible.count(v) == 1 and len(eligible) > 1)
        loss += y
        orig += initial
        regret += y-best
        change += values[0]-y
    out["cost"] = [round(x*scale, 5) for x in out["cost"]]
    out.update(loss=round(loss*scale, 5), regret=round(regret*scale, 5),
               over_initial=round((orig-loss)*scale, 5), over_keep=round(change*scale, 5))
    return out


def history(probes, journals, outcomes, draft, submitted):
    gates, decisions, deployed = [], [], []
    transitions = Counter()
    bins = defaultdict(list)
    support = [0]*3
    actual = defaultdict(lambda: [0]*4)
    unit = len(outcomes[0])*DEN
    for panel, cases in zip(journals, outcomes, strict=True):
        need(len(cases)*DEN == unit)
        losses = {}

        def price(r):
            if r not in losses:
                losses[r] = cost(panel.stats(r), cases)
            return losses[r]

        for c, k in zip(cases, panel.stats(draft.review).actions, strict=True):
            decisions.append((k, c.losses, c.losses[select(AUDIT, c.features)]))
        exposed = set()
        for p in probes:
            need(p not in (AUDIT, SHRUNK))
            x = panel.external(p)
            initial, k = select(AUDIT, x), select(draft.gate, x)
            y = price(AUDIT), price(p), price(SHRUNK)
            gates.append((k, y, y[initial]))
            cutoff = int(max(x[0]-x[2], x[1]-x[3]) > 0)
            penalty = y[k] - (min(y) if k == 0 else y[0])
            if penalty*10000 >= unit:
                exposed.add(k)
            bins[f"{k}{initial}{cutoff}"].append((y, max(0, penalty)))
        for k in exposed:
            support[k] += 1
        if submitted:
            _, path = trajectory(panel, submitted)
            last = path[-1]
            transitions[last.status] += 1
            choices = (AUDIT,) + tuple(v.review if v else None for v in submitted)
            y = tuple(price(choices[i]) if i is not None else None for i in last.alternatives)
            deployed.append((last.chosen, y, price(AUDIT)))
            record = actual[str(last.alternatives[0])]
            record[0] += 1
            k = last.chosen
            harm = y[k] - (min(q for q in y if q is not None) if k == 0 else y[0])
            record[k+1] += int(harm*10000 >= unit)
    groups = {}
    for name, group in sorted(bins.items()):
        n = len(group)
        groups[name] = [n, sum(v > 0 for _, v in group),
                        round(sum(v for _, v in group)*10000/(n*unit), 5),
                        *(round(sum(y[0]-y[k] for y, _ in group)*10000/(n*unit), 5)
                          for k in (1, 2))]
    return dict(review=summarize(decisions, DEN), gate=summarize(gates, unit),
                deployed=summarize(deployed, unit) if deployed else None,
                last=dict(transitions), acting=dict(actual), bins=groups, exposed=support)


def environment():
    probes, folds = sources()
    panels = [[Panel(j) for j in wave] for wave in folds]
    return probes, panels, read_cases()
