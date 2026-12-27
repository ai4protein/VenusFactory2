"""Exploratory omission-stability comparison under the original replay budget."""
from dataclasses import replace
from itertools import product
import json
import sys

import replay as r
from agent.scientist.evidence_lab.sequential_review import Review, Result

OUT = r.HERE / "stability.json"


def intersection(initial, values):
    """An override of the prior vote must be unanimous at any evidence score."""
    low, high = min(values), max(values)
    return max(low, min(high, initial))


def value(policy, rows):
    return sum(Result(Review(x.key, policy, x.prefix), x.follow_up).realized for x in rows)


def robust(prior, rows):
    fits = [prior.calibrate(rows)]
    fits.extend(prior.calibrate(rows[:i]+rows[i+1:]) for i in range(len(rows)))
    axes = zip(*(p.cuts for p in fits), strict=True)
    cuts = tuple(intersection(k, v) for k,v in zip(prior.cuts, axes, strict=True))
    new = replace(prior, cuts=cuts)
    return new if value(new, rows) > value(prior, rows) else prior


def check():
    for start, a, b, c in product(range(-2, 3), repeat=4):
        tests = (a, b, c)
        combined = intersection(start, tests)
        for score in range(-3, 4):
            votes = {score > cut for cut in tests}
            expected = votes.pop() if len(votes) == 1 else score > start
            r.need((score > combined) == expected, "unanimity")


def trial(source, path, prior, rotate):
    history = ()
    outcomes = []
    for g, row in enumerate(source["paths"][path], 1):
        slot = row["slot"]
        key, vector = r.decode(row, source["slots"][slot])
        if vector is None:
            outcomes.append(dict(slot=slot, action=key, gain=0, losses={}, opportunity=0, mandatory=0))
            continue
        data = history
        if rotate:
            moved = history[1:]+history[:1]
            data = tuple(replace(x, follow_up=y.follow_up) for x,y in zip(history, moved, strict=True))
        rule = robust(prior, data)
        vote = Review(key, rule, vector[:3])
        audit = Result(vote, vector[3])
        history += (audit,)
        outcomes.append(dict(slot=slot, cuts=list(rule.cuts), votes=list(vote.votes),
                             action=vote.action, gain=audit.realized, losses=audit.losses,
                             opportunity=max(0, audit.advantages[0]), mandatory=sum(audit.gains)))
    return outcomes


def compute():
    check()
    base = r.replay()
    r.need(base == json.loads(r.OUT.read_bytes()), "base drift")
    source = json.loads(r.SOURCE.read_bytes())
    report = {}
    for k, prior in r.FAMILIES.items():
        panel = base["families"][k]["records"]
        summary = {}
        report[k] = summary
        for rotate in (False, True):
            replays = {p:trial(source, p, prior, rotate) for p in panel["fixed"]}
            def flatten(paths):
                return [t for i in sorted(paths) for t in paths[i][1:]]
            fixed = flatten(panel["fixed"])
            matched = flatten(panel["rotate" if rotate else "learn"])
            new = flatten(replays)
            stayed = []
            for x, y, z in zip(fixed, matched, new, strict=True):
                if x["action"] != y["action"] and z["action"] == x["action"]:
                    stayed.append(y["gain"]-x["gain"])
            summary["rotated" if rotate else "linked"] = dict(
                records=replays, versus_fixed=r.summarize(new, fixed),
                versus_adaptive=r.summarize(new, matched),
                prior_instead=dict(good=sum(n>0 for n in stayed), bad=sum(n<0 for n in stayed),
                                   forgone=sum(max(n, 0) for n in stayed),
                                   saved=sum(max(-n, 0) for n in stayed)))
    return report


if __name__ == "__main__":
    r.need(sys.argv[1:] in (["--record"], ["--verify"]), "mode")
    result = compute()
    raw = (json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n").encode()
    if sys.argv[1] == "--record":
        with OUT.open("xb") as f:
            f.write(raw)
    r.need(OUT.read_bytes() == raw, "stability analysis")
    for k, summaries in result.items():
        for name, t in summaries.items():
            a = t["versus_fixed"]
            b = t["versus_adaptive"]
            print(k, name, "vs fixed", a["changed"], a["better"], a["worse"],
                  a["sum_gain"]/a["divisor"], a["increment"]/a["divisor"],
                  "vs adaptive", b["changed"], b["increment"]/b["divisor"], t["prior_instead"])
