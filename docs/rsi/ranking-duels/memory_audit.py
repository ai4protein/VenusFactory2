"""Post hoc attribution on the completed development runs."""

from collections import Counter
from dataclasses import replace
from fractions import Fraction as Q
from itertools import permutations, chain
from math import comb
import json
import sys

from experiment import (HERE, TASKS, Learner, Memory, describe, check, pack, hashed,
                        alternate, run, sources)
from agent.scientist.evidence_lab.ranking_duel import Probe


def coverage(rows, raw):
    out = {k:{a:[0, 0, 0] for a in "HAR"} for k in ("observed", "chosen", "menu")}

    def add(kind, action, gain):
        totals = out[kind][action]
        totals[0] += 1
        totals[1] += int(gain > 0)
        totals[2] += int(gain < 0 and i < len(rows)-1)

    for i, (r, p) in enumerate(zip(rows, raw, strict=True)):
        h = p[r["eligible"]["H"]][6]
        for a, j in r["eligible"].items():
            if a == "H":
                continue
            margin = p[j][6] - h
            add("menu", a, margin)
            add("menu", "H", -margin)
            if a != r["compare"]:
                continue
            gain = -margin if r["choice"] == "H" else margin
            add("chosen", r["choice"], gain)
            if r["probe"]:
                check(margin == r["result"])
                add("observed", r["choice"], gain)
    return out


def path(rows):
    return dict(total=sum(r["paid"] for r in rows),
                terminal=sum(r["paid"] for r in rows[1::2]),
                application=sum(r["app"] for r in rows),
                probes=sum(r["probe"] for r in rows),
                displacement=sum(r["paid"]-r["app"] for r in rows),
                tail=rows[-1]["paid"] if len(rows) % 2 else 0)


def attribute(table):
    n = len(table).bit_length()-1
    check(len(table) == 1 << n)
    values = []
    for i in range(n):
        v = [Q(0), Q(0)]
        for mask, before in enumerate(table):
            if mask & (1 << i):
                continue
            after = table[mask | (1 << i)]
            for j in range(2):
                v[j] += Q(after[j]-before[j], n*comb(n-1, mask.bit_count()))
        values.append(v)
    for j in range(2):
        check(sum(c[j] for c in values) == table[-1][j]-table[0][j])
    return values


def reconstruct(rows):
    memory = []
    for row in rows:
        if not row["probe"]:
            continue
        a, i = row["compare"], row["eligible"]
        p = row["features"]
        delta = tuple(x-y for x, y in zip(p[i[a]], p[i["H"]], strict=True))
        memory.append(Probe(a, tuple(row["cue"]), delta, row["result"], row["choice"] == "H"))
    return Memory(tuple(memory))


def one(task, i, window):
    saved = json.loads((HERE/f"{task}{i}.json").read_bytes())
    cohort = list(chain.from_iterable(window[:4]))
    rows = saved["training"]
    coverage_counts = coverage(rows, cohort)
    for r, p in zip(rows, cohort, strict=True):
        r["features"] = [row[:6] for row in p]
    history = reconstruct(rows)
    check(pack(describe(history)) == pack(saved["checkpoints"][4]))
    records = history.records
    n = len(records)
    check(n <= 8)  # Observed maximum. This calculation is exponential.
    raw = window[4]

    def score(items):
        result, _ = run(raw, Learner(memory=Memory(items)), "full", freeze=True)
        z = path(result)
        return z["total"], z["terminal"]

    table = [score(tuple(r for j, r in enumerate(records) if mask & (1 << j)))
             for mask in range(1 << n)]
    start = path(saved["challenge"]["0"]["full"])
    end = path(saved["challenge"]["4"]["full"])
    check(table[0] == (start["total"], start["terminal"]))
    check(table[-1] == (end["total"], end["terminal"]))
    shapley = attribute(table)
    details = []
    for j, (v, r) in enumerate(zip(shapley, records, strict=True)):
        action = "H" if r.held else r.move
        kind = "tie" if r.outcome == 0 else "error" if r.mistake else "success"
        details.append(dict(index=j, action=action, kind=kind, value=list(map(str, v))))
    assignments = []
    for order in sorted(set(permutations(r.outcome for r in records))):
        items = tuple(replace(r, outcome=y) for r, y in zip(records, order, strict=True))
        z = score(items)
        assignments.append((order, z))
    rotated = path(saved["challenge"]["4"]["rotate"])
    labels = tuple(p.outcome for p in alternate(history, "rotate", task, i).records)
    check(dict(assignments)[labels] == (rotated["total"], rotated["terminal"]))
    return dict(coverage=coverage_counts, start=start, end=end, subsets=table,
                attribution=details, permutations=assignments)


def distribution(reports, k):
    out = Counter({0:1})
    for r in reports:
        scores = Counter(hits[k] for _, hits in r["permutations"])
        added = Counter()
        for j, a in out.items():
            for score, n in scores.items():
                added[j+score] += a*n
        out = added
    target = sum(t["subsets"][-1][k] for t in reports)
    return dict(observed=target, frequencies=sorted(out.items()), size=sum(out.values()),
                at_least=sum(n for j, n in out.items() if j >= target))


def summarize(reports):
    coverage_streams = {}
    for k in ("observed", "chosen", "menu"):
        coverage_streams[k] = {}
        for action in "HAR":
            a = [r["coverage"][k][action] for r in reports]
            coverage_streams[k][action] = dict(comparisons=sum(b[0] for b in a),
                                               success=sum(b[1] > 0 for b in a),
                                               early_error=sum(b[2] > 0 for b in a))
    tally = {}
    all_items = []
    for stream, r in enumerate(reports):
        for row in r["attribution"]:
            for label in [row["kind"], row["action"]]:
                old = tally.get(label, [Q(0), Q(0)])
                tally[label] = [v+Q(x) for v, x in zip(old, row["value"], strict=True)]
            all_items.append(dict(stream=stream, **row))
    for endpoint in range(2):
        check(sum(tally.get(a, [0, 0])[endpoint] for a in "HAR") ==
              sum(t["subsets"][-1][endpoint]-t["subsets"][0][endpoint] for t in reports))
    totals = {when:{key:sum(r[when][key] for r in reports)
                    for key in reports[0][when]} for when in ("start", "end")}
    return dict(coverage=coverage_streams,
                largest=max(all_items, key=lambda row: abs(Q(row["value"][1]))),
                attribution={k:list(map(str, v)) for k, v in tally.items()},
                paid=distribution(reports, 0), terminal=distribution(reports, 1),
                totals=totals)


def main(create):
    outputs = {}
    for task in TASKS:
        reports = [one(task, i, w) for i, w in enumerate(sources(task))]
        summary = summarize(reports)
        print(task, summary["coverage"], summary["attribution"])
        print(summary["largest"], summary["totals"])
        for k in ("paid", "terminal"):
            print(k, summary[k]["at_least"], summary[k]["size"])
        outputs[task] = dict(streams=reports, summary=summary)
    path = HERE/"audit.json"
    content = pack(outputs)
    if create:
        with path.open("xb") as handle:
            handle.write(content)
    check(path.read_bytes() == content)
    print(hashed(content))


if __name__ == "__main__":
    check(sys.argv[1:] in ([], ["--create"]))
    main(bool(sys.argv[1:]))
