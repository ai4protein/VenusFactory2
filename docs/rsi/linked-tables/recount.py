"""Structural checks and descriptive analyses. No network access."""
from collections import Counter
from fractions import Fraction as Q
import json

from campaign import FILES, DEPTH, LIMIT
from diagnostic import diagnostic
from links import LABELS
from source import ROOT, need, pack, sha
from support import sign, stats


def validate(d):
    need(d["sources"] == {n: sha((ROOT/n).read_bytes()) for n in FILES})
    need(d["selected"] == min(LIMIT, d["roster"]["counts"][str(DEPTH)]))
    need(d["selected"] == sum(d["status"].values()))
    need(len(d["component"]) == len(d["groups"]) == d["status"].get("complete", 0))
    need(d["documents"].get("used", 0) >= len(d["groups"])*3)
    need(sum(d["documents"].values()) <= DEPTH*3*d["selected"])
    for stage in ("search", "xml"):
        v = d["events"][stage]
        need(v["start"] == v.get("success", 0) + v.get("failed", 0))
        need(v.get("failed", 0) == sum(n for k, _, _, n in d["failures"] if k == stage))
    for i, (component, rows) in enumerate(zip(d["component"], d["groups"], strict=True)):
        need(type(component) is int and 0 <= component <= i and d["component"][component] == component)
        need(len(rows) == 3)
        for w in rows:
            need(set(w) == {"n", "scores", "partial", "split"})
            need(type(w["n"]) is int and 2 <= w["n"] <= 20)
            need(all(type(w[k]) is int and w[k] in (0, 1) for k in ("partial", "split")))
            need(len(w["scores"]) == len(LABELS))
            for k, (hit, size, inside) in enumerate(w["scores"]):
                need(all(type(v) is int for v in (hit, size, inside)))
                need(0 <= hit <= inside <= 1 and 1 <= size <= w["n"])
                need(size != 1 or hit == inside)
                need(size != w["n"] or inside == 1)
                need(k < 4 or size == 1)
            need(sum(w["scores"][k][0] for k in (4, 5)) == 1 if w["n"] == 2 else
                 sum(w["scores"][k][0] for k in (4, 5)) <= 1)


def table(groups, mode):
    def matrix(pairs):
        return [[pairs.count((i,j)) for j in (-1,0,1)] for i in (-1,0,1)]
    triples = [tuple(sign(w, mode) for w in rows) for rows in groups]
    return dict(all=matrix([t[1:] for t in triples]),
                w0=[matrix([t[1:] for t in triples if t[0] == k]) for k in (-1,0,1)])


def independent(d, report):
    # Recount signed contrasts directly using integer arithmetic.
    results = report["opportunities"]
    for mode, cells in results.items():
        m = Counter()
        for rows in d["groups"]:
            pair = []
            for row in rows[1:]:
                (u, a, inside_a), (v, b, inside_b) = row["scores"][:2]
                delta = u-v
                if mode == "uniform":
                    delta = inside_a*b - inside_b*a
                elif mode == "unique" and a*b > 1:
                    delta = 0
                pair.append(0 if delta == 0 else 1 if delta > 0 else -1)
            m[tuple(pair)] += 1
        need(cells["flip"] == m[1,-1]+m[-1,1])
        need(cells["repeat"] == m[-1,-1]+m[1,1])
        need(cells["keep_vs_follow_w1"] == m[-1,-1]+m[-1,1])
        need(cells["informative_both"] == cells["flip"]+cells["repeat"])
        need(cells["w2_different"] == len(d["groups"])-sum(m[x,0] for x in (-1,0,1)))
    for t, window in enumerate(report["windows"]):
        for i, method in enumerate(LABELS):
            records = [r[t]["scores"][i] for r in d["groups"]]
            value = window["methods"][method]
            need(value["correct"] == sum(r[0] for r in records))
            need(Q(value["uniform"]) == sum(1/Q(r[1]) for r in records if r[2]))


def evaluate(d):
    validate(d)
    report = stats(d)
    independent(d, report)
    modes = ("fixed", "uniform", "unique")
    full = [g for g in d["groups"] if not any(w["partial"] for w in g)]
    three = [g for g in d["groups"] if all(w["n"] >= 3 for w in g)]
    tables = {name: {mode: table(subset, mode) for mode in modes}
              for name, subset in [("primary", d["groups"]), ("complete_names", full),
                                   ("at_least_three", three)]}
    return dict(summary=report, tables=tables, diagnostic=diagnostic(d))


def calculate():
    return pack(evaluate(json.loads((ROOT/"observations.json").read_bytes())))
