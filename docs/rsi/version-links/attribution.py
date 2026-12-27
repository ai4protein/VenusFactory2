"""Post hoc decomposition of published transfer scores on frozen histories.

E, G and offer indices start at one, generator sequences at zero. Scores are
Brier basis points. Deletions omit terms from the paired mean, without changing
any subsequent history. Slot counts, permutations and sequences do not count
as independent observations. No policy is chosen or refitted by this analysis.
"""
from collections import Counter, defaultdict
from fractions import Fraction as Q
from itertools import product
import json
from typing import NamedTuple

from reader import BASE, digest, require, save, wire

REVISIONS = (1, 3, 5)
ZERO = Q()


class Change(NamedTuple):
    episode: int
    wave: int
    candidate: int
    sequence: int
    actions: str
    forced: str
    delta: Q


def _name(p, rev, mode):
    return f"{p}-carry-r{rev}-{mode}"


def _payoff(action, pair):
    b, c = pair[2:]
    return {"R": ZERO, "W": b/2, "A": (b+c)/2}[action]


def _reconcile(panel, episode):
    """Check recorded actions against all wave returns and hindsight costs."""
    for key, arm in panel["policies"].items():
        actions, forced = arm["actions"], arm["forced"]
        require(len(actions) == len(forced) == 20 and set(forced) <= {"0", "1"}, "action length")
        costs = [ZERO]*4
        averages = []
        for g, wave in enumerate(episode):
            total = ZERO
            for j, offer in enumerate(wave):
                i = 4*g+j
                choice = actions[i]
                require(choice == "R" or choice == "WA"[int(forced[i])], "continuation")
                got = _payoff(choice, offer)
                total += got
                if g:
                    best = max(offer[2], offer[2]+offer[3])/2
                    if choice == "R":
                        costs[0] += max(ZERO, best)
                    else:
                        costs[1] += max(ZERO, -best)
                        costs[2+(choice == "A")] += best-got
            averages.append(total/4)
        require(arm["waves"] == list(map(str, averages)) and arm["mean"] == str(sum(averages[1:])/4)
                and arm["costs"] == list(map(str, costs)), "payoff reconciliation")
        if key not in ("accept", "withdraw", "refuse"):
            for k in ("actions", "forced"):
                require(arm[k][:4] == panel["policies"]["fixed"][k][:4], "G1 leakage")


def _rotation(episodes, panels):
    """Count each donor once. G5 has no later decision to influence."""
    counts = []
    for e, episode in enumerate(episodes):
        for g, wave in enumerate(episode):
            row = Counter()
            for original, donor in zip(wave, wave[1:]+wave[:1], strict=True):
                early = (sum(original[:2]) > 0) != (sum(donor[:2]) > 0)
                trial = (original[2] > 0) != (donor[2] > 0)
                row.update(dict(pairs=1, changed=original[2:] != donor[2:], across=early,
                                trial_sign=trial, either=early or trial, both=early and trial))
            row.update(dict(groups=1, across_groups=bool(row["across"]),
                            either_groups=bool(row["either"])))
            counts.append(row)
        for name, tally in panels[e]["attribution"].items():
            expected = {k: sum(x[k] for x in counts[-5:]) if name.endswith("-rotated") else 0
                        for k in ("changed", "across")}
            require(tally == expected, "donor counts")

    def total(items):
        return {k: sum(x[k] for x in items) for k in counts[0]}

    return dict(all=total(counts), preceding=total([x for i, x in enumerate(counts) if i % 5 < 4]),
                by_wave=[total(counts[g::5]) for g in range(5)])


def _changes(episodes, panels, before, after):
    for e, episode in enumerate(episodes):
        arms = panels[e]["policies"]
        for p in range(3):
            a, b = (arms[_name(p, *k)] for k in (before, after))
            for g, j in product(range(1, 5), range(4)):
                pos = g*4+j
                old, new = a["actions"][pos], b["actions"][pos]
                offer = episode[g][j]
                yield Change(e+1, g+1, j+1, p, old+new, a["forced"][pos]+b["forced"][pos],
                             _payoff(new, offer)-_payoff(old, offer))


def _summary(rows):
    n = len(rows)
    entry = [r for r in rows if r.actions.count("R") == 1]
    keep = [r for r in rows if r.actions in ("AW", "WA")]
    active = entry+keep

    def summary(group):
        return dict(count=len(group), better=sum(x.delta > 0 for x in group),
                    worse=sum(x.delta < 0 for x in group),
                    contribution=str(sum((r.delta for r in group), ZERO)/n))

    return dict(pairs=n, mean=summary(rows)["contribution"], entry=summary(entry), keep=summary(keep),
                forced=sum(r.forced in ("10", "01") for r in rows),
                forced_only=sum(r.actions == "RR" and r.forced in ("10", "01") for r in rows),
                both_changed=sum(r.forced in ("10", "01") for r in entry),
                active_groups=len({r[:2] for r in active}), active_slots=len({r[:3] for r in active}),
                transitions={key: summary([r for r in active if r.actions == key])
                             for key in sorted({r.actions for r in active})})


def _delete(rows, key):
    """Omit an entire shared unit, including every repeated decision on it."""
    grouped = defaultdict(list)
    total = ZERO
    for r in rows:
        grouped[key(r)].append(r.delta)
        total += r.delta
    if len(grouped) == 1:
        return None
    means = {k: (total-sum(v))/(len(rows)-len(v)) for k, v in grouped.items()}
    lo, hi = min(means.values()), max(means.values())
    return dict(units=len(means), negative=sum(x < 0 for x in means.values()),
                positive=sum(x > 0 for x in means.values()), zero=sum(x == 0 for x in means.values()),
                minimum=str(lo), maximum=str(hi),
                first_min=list(min(k for k in means if means[k] == lo)),
                first_max=list(min(k for k in means if means[k] == hi)),
                # A zero-sum omitted group cannot reverse a nonzero direction.
                nonzero_omissions={"/".join(map(str, k)): str(means[k])
                                   for k, v in sorted(grouped.items()) if sum(v)})


def _contrast(rows, stats):
    units = dict(episode=(0,), wave=(1,), candidate=(2,), sequence=(3,),
                 episode_wave=(0, 1), opportunity=(0, 1, 2))
    deletion = {name: _delete(rows, lambda r: tuple(r[i] for i in axes)) for name, axes in units.items()}
    detail = []
    grouped = defaultdict(list)
    for r in rows:
        if r.actions[0] != r.actions[1] or r.forced[0] != r.forced[1]:
            grouped[r[:3]].append(r)
    for (e, g, j), subset in sorted(grouped.items()):
        i = 20*(e-1)+4*(g-1)
        detail.append(dict(episode=e, wave=g, candidate=j,
                           trial_audit_sizes=stats["batch_sizes"][i+2:i+4],
                           trial_audit_journals=stats["batch_journals"][i+2:i+4],
                           contribution=str(sum(x.delta for x in subset)/len(rows)),
                           changes=[[x.sequence, x.actions, x.forced, str(x.delta)] for x in subset]))
    return dict(overall=_summary(rows), deletions=deletion, changed_slots=detail,
                by_episode=[_summary([r for r in rows if r.episode == e])
                            for e in range(1, stats["episodes"]+1)],
                by_sequence=[_summary([r for r in rows if r.sequence == p]) for p in range(3)])


def _cross(a, b):
    """Common action changes, counted at each level of clustering."""
    def events(rows, n):
        return {r[:n] for r in rows if r.actions[0] != r.actions[1]}
    return {key: len(events(a, n) & events(b, n))
            for n, key in ((2, "episode_wave"), (3, "opportunity"), (4, "opportunity_sequence"))}


def analyze(offers, results, design):
    """Pure function of the three public JSON objects. All means are exact."""
    require(design["published"] is True and design["offer_digest"] == digest(wire(offers))
            and results["design"] == digest(wire(design)), "public inputs")
    stats = design["stats"]
    n = stats["episodes"]
    panels = results["episodes"]
    require(n == len(panels) == len(offers) and 0 <= n <= 8, "episode count")
    report = dict(episodes=n, scores=digest(wire(results)), design=results["design"],
                  units="Brier basis points", ordering="episode, wave, candidate from 1, sequence from 0",
                  omission="fixed histories and actions, paired mean over remaining terms")
    if not n:
        return report
    require(len(stats["batch_sizes"]) == len(stats["batch_journals"]) == n*20, "batch counts")
    episodes = [[[tuple(map(Q, x)) for x in wave] for wave in ep] for ep in offers]
    for ep, panel in zip(episodes, panels, strict=True):
        require(len(ep) == 5 and all(len(w) == 4 and all(len(x) == 4 for x in w) for w in ep),
                "offer dimensions")
        _reconcile(panel, ep)
    contrasts, changes = {}, {}
    for a, b in ((1, 3), (3, 5)):
        name = f"r{b}-r{a}"
        rows = list(_changes(episodes, panels, (a, "matched"), (b, "matched")))
        changes[name] = rows
        contrasts[name] = _contrast(rows, stats)
        ref = results["comparisons"]["increments"]["carry"][name]
        for axis in ("by_episode", "by_sequence"):
            require([v["mean"] for v in contrasts[name][axis]] == ref[axis], "paired returns")
        require(contrasts[name]["overall"]["mean"] == ref["mean"], "carry increment")
    means = {}
    for rev in REVISIONS:
        name = f"r{rev}-matched-minus-rotated"
        rows = list(_changes(episodes, panels, (rev, "rotated"), (rev, "matched")))
        changes[name] = rows
        contrasts[name] = _contrast(rows, stats)
        for mode in ("matched", "rotated"):
            total = sum(Q(ep["policies"][_name(p, rev, mode)]["mean"])
                        for ep in panels for p in range(3))
            means[f"r{rev}-{mode}"] = str(total/(3*n))
    require(contrasts["r5-matched-minus-rotated"]["overall"]["mean"] ==
            results["comparisons"]["contrasts"]["carry-r5-vs-rotated"]["mean"], "matched control")
    overlaps = {a+" vs "+b: _cross(changes[a], changes[b]) for a in changes for b in changes if a < b}
    report.update(checked_actions=20*sum(len(p["policies"]) for p in panels),
                  candidates=stats["alternatives"], carry_means=means,
                  contrasts=contrasts, rotation=_rotation(episodes, panels), overlap=overlaps)
    return report


if __name__ == "__main__":
    inputs = [json.loads((BASE/f"transfer_{part}.json").read_bytes())
              for part in ("offers", "results", "design")]
    output = analyze(*inputs)
    save(BASE/"attribution.json", output)
    print("Episodes", output["episodes"], "actions checked", output.get("checked_actions", 0))
