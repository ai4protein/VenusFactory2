"""Additional controls for the conditional one-vote replay."""
from collections import defaultdict
from fractions import Fraction

from agent.scientist.evidence_lab.vote_credit import correction
from tally import need


def controls(meta, memory, episode, decisions):
    def row(name, used, gain):
        return dict(**meta, method=name, used=used, gain=gain)

    yield row("logged", episode.used, 0)
    for d in (*decisions, correction(memory, episode, "rotated_hindsight")):
        yield row(d.method, d.used, d.gain)
    unchanged = episode.used, 0
    flips = [episode.flip(j) for j in range(episode.reached)]
    for j in range(3):
        for advance in (False, True):
            change = j < episode.reached and advance != episode.votes[j]
            yield row(f"force_{j+1}_{int(advance)}", *(flips[j] if change else unchanged))
    for k in range(4):
        first = min(k, episode.used)
        yield row(f"prefer_{k}", *(flips[first] if k != episode.used else unchanged))
    yield row("ceiling", *max([unchanged, *flips], key=lambda x:x[1]))


def summarize(rows):
    """Paired contrasts with both trained rules on each available path."""
    by_case = defaultdict(dict)
    for r in rows:
        case = by_case[r["g"], r["arm"], r["line"], r["episode"]]
        need(r["method"] not in case, "repeated comparator")
        case[r["method"]] = r
    panel = defaultdict(list)
    for (g, arm, line, _), case in by_case.items():
        need(len(case)==18 and len({r["stage_slots"] for r in case.values()})==1,
             "incomplete comparator panel")
        for name, r in case.items():
            need(r["gain"] <= case["ceiling"]["gain"], "unattainable payoff")
            trial = (line, g, 4*r["stage_slots"], r["gain"],
                     case["continuation"]["gain"], case["hindsight"]["gain"])
            panel[g, arm, name].append(trial)
            panel[0, "pooled", name].append(trial)
            if g > 1:
                panel[0, arm, name].append(trial)

    for (g, arm, name), group in sorted(panel.items()):
        lines = {v[0] for v in group}
        counts = defaultdict(lambda: [0,0])
        for _, year, n, x, _, _ in group:
            counts[year][0] += x
            counts[year][1] += n
        equal = sum(Fraction(100*x,n) for x,n in counts.values()) / len(counts)
        out = dict(g=g, arm=arm, method=name, slots=sum(p[2] for p in group),
                   gain=sum(p[3] for p in group), equal_panel_rate=round(float(equal), 8))
        for column, source in ((4,"w"), (5,"v")):
            def contrast(sample):
                return sum(v[column]-v[3] for v in sample)

            omitted = []
            for line in sorted(lines):
                held = [v for v in group if v[0]!=line]
                if held:
                    omitted.append(round(100*contrast(held)/sum(v[2] for v in held),8))
            out[source+"_minus_control"] = contrast(group)
            out[source+"_low"] = min(omitted, default=None)
            out[source+"_high"] = max(omitted, default=None)
        yield out
