"""Pair each editor with the same parent, publication stream and future pools."""
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction
import json
from pathlib import Path
from random import Random
from statistics import mean
import sys

import crosscheck
import placebo
from inventory import HERE, digest, pack, require, save
from projection import calendar, balance, period, SHA, PIN

sys.path.insert(0, str(HERE.parents[2]/"src"))
from agent.scientist.evidence_lab.reading_editor import Pool, Rule, correct, blend, summarize
sys.path.pop(0)

EQUAL = Rule((20,)*6)
BASE = [Rule(tuple(120*int(i == j) for j in range(6))) for i in range(6)] + [EQUAL]
COUNT = 32
OUTCOMES = ("frozen", "paired", "permuted", "simulated", "peer", "others",
            "selector", "supervised", "ceiling")
REPS = dict(others=6, permuted=COUNT, simulated=COUNT)


def read(pool):
    require(type(pool) is list and len(pool) == 8)
    require(all(type(r) is list and len(r) == 7 for r in pool))
    data = Pool(tuple(tuple(r[:-1]) for r in pool))
    labels = tuple(r[6] for r in pool)
    require(all(type(y) is int and y in (0, 1) for y in labels))
    return data, labels


def check_panel(panel, flow, days):
    assigned = balance(days)
    counts = Counter((period(y), assigned[j]) for y,j in filter(None, days) if period(y))
    require(len(panel) == 5 and all(len(w) == 8 for w in panel))
    for w, wave in enumerate(panel):
        positives = 0
        for s, stream in enumerate(wave):
            whole, extra = divmod(counts[w+1, s], 8)
            require(len(stream) == flow["pools"][w][s] == whole and whole > 0)
            require(flow["dropped"][w][s] == extra)
            for pool in stream:
                positives += sum(read(pool)[1])
        require(positives == flow["targets"][w])


@dataclass(frozen=True)
class Block:
    window: int
    stream: int
    history: list
    test: list


def block(panel, window, stream):
    require(type(window) is int and 1 <= window < 5)
    require(type(stream) is int and 0 <= stream < 8)
    # Coordinates identify cases, even for repeated numeric feature vectors.
    past = [(w, stream, i) for w in range(window) for i in range(len(panel[w][stream]))]
    target = [(window, stream, i) for i in range(len(panel[window][stream]))]
    require(past and target and len(set(past+target)) == len(past)+len(target))
    require(all(w < window and s == stream for w,s,i in past))
    return Block(window, stream, [panel[w][s][i] for w,s,i in past],
                 [panel[w][s][i] for w,s,i in target])


def reviews(history, parent):
    return [parent.commit(data).reveal(labels) for data, labels in history]


def indices(rule, matrix):
    choice = rule.choose(matrix)
    require(list(choice) == crosscheck.pick(matrix.ranks, rule.weights))
    return choice


def controls(history, paths):
    best = max(range(7), key=lambda j: sum(x.yield_count() for x in paths[j]))
    signals = tuple(sum(2*row[j]-7 for items, labels in history
                        for row, y in zip(items.ranks, labels) if y) for j in range(6))
    return best, blend(EQUAL, signals, 120)


def propose(raw, final_history):
    """Reads only the history. Every parent and assignment has the same pools."""
    history = list(map(read, raw))
    paths = [reviews(history, p) for p in BASE]
    info = [summarize(p, path) for p, path in zip(BASE, paths)]
    best, supervised = controls(history, paths)
    proposals = []
    exposure = [0]*COUNT
    opportunities = matched = 0
    for j, (parent, path) in enumerate(zip(BASE, paths)):
        w = list(parent.weights)
        paired = correct(parent, info[j])
        require(list(paired.weights) == crosscheck.revise(raw, w) == placebo.observed(raw, w))
        others = [correct(parent, info[(j+q) % 7]) for q in range(1, 7)]
        mixed, simulated = [], []
        opportunities += info[j].correctable
        for k in range(COUNT):
            rng = Random(510000+k)
            wrong = [r.shuffle(rng) for r in path]
            if final_history:
                exposure[k] += sum(a.labels != b.labels and 0 in
                                   [a.labels[i] for i in a.decision.selected]
                                   and sum(a.labels) > a.yield_count()
                                   for a,b in zip(path, wrong))
            reassigned = summarize(parent, wrong)
            require(reassigned.correctable == info[j].correctable)
            step = correct(parent, reassigned)
            require(list(step.weights) == crosscheck.revise(raw, w, "permuted", 510000+k))
            mixed.append(step)
            vector, changed = placebo.placebo(raw, w, 620000+k)
            matched += changed
            simulated.append(Rule(tuple(vector)))
        proposals.append(dict(frozen=[parent], paired=[paired], permuted=mixed, simulated=simulated,
                              peer=[others[0]], others=others, selector=[BASE[best]],
                              supervised=[supervised]))
    report = dict(eligible=opportunities, shifted=exposure if final_history else [],
                  placebo_changes=matched, placebo_total=len(raw)*7*COUNT,
                  selector=best, earlier=len(raw))
    return proposals, report


def score(raw, proposals):
    # Plan for all parents first. Consult the audit only after choices are fixed.
    matrices = [Pool(tuple(tuple(r[:-1]) for r in group)) for group in raw]
    selections = {}
    for plans in proposals:
        for choices in plans.values():
            for rule in choices:
                if rule not in selections:
                    selections[rule] = [indices(rule, m) for m in matrices]
    truth = [read(group)[1] for group in raw]
    values = {r: [sum(y[i] for i in pair) for y, pair in zip(truth, row)]
              for r, row in selections.items()}
    ceiling = [max(values[p][i] for p in BASE) for i in range(len(raw))]
    diverse = sum(len({frozenset(selections[p][i]) for p in BASE}) > 1 for i in range(len(raw)))

    def encode(rule):
        return dict(w=list(rule.weights), choice="".join(str(i) for pair in selections[rule]
                                                         for i in pair))
    table = []
    trace = []
    for p, plans in zip(BASE, proposals, strict=True):
        own = plans["paired"][0]
        row = dict(ceiling=sum(ceiling))
        changes = {}
        for tag, group in plans.items():
            require(len(group) == REPS.get(tag, 1))
            row[tag] = sum(sum(values[q]) for q in group)
            changes[tag] = sum(set(a) != set(b) for q in group
                               for a,b in zip(selections[own], selections[q]))
        differences = [a-b for a,b in zip(values[own], values[p])]
        changed = dict(better=sum(d>0 for d in differences), worse=sum(d<0 for d in differences),
                       gained=sum(max(0,d) for d in differences), lost=sum(max(0,-d) for d in differences),
                       replaced=sum(len(set(a)-set(b)) for a,b in zip(selections[own], selections[p])))
        require(changed["gained"]-changed["lost"] == row["paired"]-row["frozen"])
        table.append(dict(hits=row, different=changes, counts=changed))
        trace.append({tag: [encode(q) for q in group] for tag,group in plans.items()})
    return dict(n=len(raw), diverse=diverse, parents=table), trace


def average(rows, parents, method, key="hits"):
    scale = REPS.get(method, 1)
    return mean(Fraction(item["parents"][p][key][method], item["n"]*scale)
                for item in rows for p in parents)


def detail(rows, parents=range(7)):
    return {m: average(rows, parents, m) for m in OUTCOMES}


def gains(data):
    return {m: data["paired"]-v for m,v in data.items() if m not in ("paired","ceiling")}


def clean(value):
    if isinstance(value, Fraction):
        return round(float(value), 9)
    if isinstance(value, list):
        return [clean(x) for x in value]
    if isinstance(value, dict):
        return {k: clean(x) for k,x in value.items()}
    return value


def aggregate(panel, rows):
    require(len(rows) == 32)
    means = detail(rows)
    windows = [detail(rows[w*8:w*8+8]) for w in range(4)]
    parents = [detail(rows, [j]) for j in range(7)]
    deleted = [gains(detail([r for r in rows if r["stream"] != s])) for s in range(8)]
    last = rows[-8:]
    eligible = sum(r["history"]["eligible"] for r in last)
    shift = [sum(r["history"]["shifted"][k] for r in last) for k in range(COUNT)]
    correctable = [sum(summarize(EQUAL, reviews(list(map(read, pool)), EQUAL)).correctable
                       for pool in wave) for wave in panel[:4]]
    differing = {tag: average(rows, range(7), tag, "different") for tag in OUTCOMES
                 if tag not in ("paired", "ceiling")}
    best = max(p["frozen"] for p in parents)
    total = sum(r["n"] for r in rows)
    diversity = sum(r["diverse"] for r in rows)
    pool_sizes = [len(group) for wave in panel for group in wave]
    gates = dict(
        coverage=min(pool_sizes) >= 3 and total >= 160,
        disagreement=(10*diversity >= 3*total and means["ceiling"]-best >= Fraction(1,10)
                      and sum(v >= 8 for v in correctable) >= 3),
        assignment=(eligible > 0 and sum(5*v >= eligible for v in shift) >= 24
                    and differing["permuted"] >= Fraction(1,10)),
        predictive=(all(x[t] > 0 for x in [gains(means)]+deleted for t in ("frozen","permuted"))
                    and means["paired"] > means["peer"]
                    and sum(d["paired"] > d["permuted"] for d in windows) >= 3),
        strength=(max(means[m] for m in ("paired","selector","supervised"))-best
                  >= Fraction(1,50) and parents[6]["paired"] > parents[6]["frozen"]))
    counts = Counter()
    for row in rows:
        for p in row["parents"]:
            counts.update(p["counts"])
            counts["sets_changed"] += p["different"]["frozen"]
    return clean(dict(checks=gates, passed=all(gates.values()), mean=means,
                      windows=windows, parents=parents, differences=gains(means),
                      dropped_stream=deleted, best_fixed=best, different=differing,
                      against_best=means["paired"]-best, switches=dict(counts),
                      correctable=correctable, eligible=eligible, shifted=shift,
                      smallest=min(pool_sizes), assessment=total, diverse=diversity,
                      simulated_moved=sum(r["history"]["placebo_changes"] for r in rows),
                      simulated_total=sum(r["history"]["placebo_total"] for r in rows)))


def evaluate(panel):
    rows, actions = [], []
    for window in range(1, 5):
        for stream in range(8):
            case = block(panel, window, stream)
            plans, meta = propose(case.history, window == 4)
            payload, trace = score(case.test, plans)
            rows.append(dict(window=window+1, stream=stream, history=meta, **payload))
            actions.append(trace)
    return dict(results=aggregate(panel, rows), blocks=rows), actions


def load(root, pin):
    raw = (root/"projection.lock").read_bytes()
    require(digest(raw) == pin)
    refs = json.loads(raw)
    require(refs["archive"] == SHA and refs["sampling"] == PIN)
    for name, key in [("panel.json", "panel"), ("flow.json", "flow"), ("projection.jsonl", "events")]:
        require(digest((root/name).read_bytes()) == refs[key])
    panel = json.loads((root/"panel.json").read_bytes())
    flow = json.loads((root/"flow.json").read_bytes())
    check_panel(panel, flow, calendar())
    return panel


def run(folder, pin, write):
    panel = load(folder, pin)
    summary, decisions = evaluate(panel)
    result = summary["results"]
    print(result["checks"], result["mean"], result["against_best"])
    refs = dict(projection=pin, decisions=digest(pack(decisions)), summary=digest(pack(summary)))
    artifacts = {"decisions.json": decisions, "summary.json": summary, "analysis.lock": refs}
    for name, item in artifacts.items():
        path = folder/name
        if write:
            save(path, item)
        require(pack(item) == path.read_bytes())
    return digest(pack(refs))


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--save":
        print(run(Path(sys.argv[2]), sys.argv[3], True))
    else:
        require(len(sys.argv) == 1)
        refs = json.loads((HERE/"analysis.lock").read_bytes())
        print(run(HERE, refs["projection"], False))
