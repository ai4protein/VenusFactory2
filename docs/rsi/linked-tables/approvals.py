"""Descriptive audit of approval errors on the previously exposed counts."""
from collections import Counter
import json

from diagnostic import assignments, case, fit, ARMS, REFERENCE
from historical import ORIGINAL, views
from source import ROOT, sha, pack, need


def vote(node, fields):
    if type(node) is int:
        need(node in (0, 1))
        return node
    if type(node) is str:
        return fields[node]
    if node[0] == "sub":
        need(node[1] == 0)
        return -vote(node[2], fields)
    need(node[0] == "ifpos")
    return vote(node[2] if vote(node[1], fields)>0 else node[3], fields)


def direction(value):
    return (value>0)-(value<0)


def utility(rule, windows):
    # Independent interpreter for this sign compiler. Use the original hit
    # counts for all outcomes. No normalization by document or token volume.
    programs = rule.to_data()
    (a, b), (c, d), (x, y) = windows
    s, t = direction(a-b), direction(c-d)
    enter = vote(programs["entry"], {"u": s}) > 0
    keep = vote(programs["keep"], {"prefix_delta": s, "trial_delta": t}) > 0
    return (c if enter else d) + (x if enter and keep else y)


def audit(panel, published):
    folds = assignments(panel["groups"])
    need(folds == published["folds"])
    out = {}
    for name, options in ARMS.items():
        effects = [dict() for _ in range(3)]
        for detail in published["details"]:
            counts, signed = views(panel, detail["pair"], detail["reverse"])
            batches = [tuple(case(i, row) for i, row in enumerate(signed["groups"]) if folds[i] == k)
                       for k in range(7)]
            for k in range(7):
                rows = [v for i, v in enumerate(counts) if folds[i] == k]
                policies, log = fit([batches[(k+i)%7] for i in range(1, 7)], *options)
                prior = REFERENCE
                for g, ((offer, active), record) in enumerate(zip(policies[1:], log, strict=True)):
                    kind = record["decision"]
                    if kind == "reject" and offer == prior:
                        kind = "unchanged"
                    if kind == "revise" and active != offer:
                        kind = "partial"
                    scores = [sum(utility(r, paper) for paper in rows) for r in (prior, offer, active)]
                    old, proposed, installed = scores
                    entry = effects[g].setdefault(kind, Counter())
                    comparison = proposed-old if kind in ("reject", "unchanged") else installed-old
                    entry.update(cases=1, prior=old, offer=proposed, installed=installed,
                                 better=int(comparison>0), equal=int(comparison==0), worse=int(comparison<0))
                    prior = active
        for g, generation in enumerate(effects):
            need(sum(c["cases"] for c in generation.values()) == 42)
            for k, stage, i in (("prior","active",g), ("offer","submitted",g+1), ("installed","active",g+1)):
                need(sum(c[k] for c in generation.values()) == published["totals"][name][stage][i]["hits"])
        out[name] = effects
    return out


def calculate():
    data = (ROOT.parent/"section-review"/"decisions"/"study.json").read_bytes()
    need(sha(data) == ORIGINAL)
    archived = (ROOT/"historical.json").read_bytes()
    need(sha(archived) == "8a8694f2d776b15437fc03e573c85b51b4b9e49556838aee2757c705eba8ac99")
    return pack(audit(json.loads(data)["panels"][-1], json.loads(archived)))


if __name__ == "__main__":
    data = calculate()
    with (ROOT/"approvals.json").open("xb") as stream:
        stream.write(data)
    print(sha(data))
    for i, gen in enumerate(json.loads(data)["aligned"], 1):
        print(i, {k: (v["cases"], v["offer"]-v["prior"], v["installed"]-v["prior"],
                      v["better"], v["worse"]) for k, v in gen.items()})
