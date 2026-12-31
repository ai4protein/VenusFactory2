"""Score a complete factorial set of reviews, with different input types by phase."""
from collections import Counter
import sys

import numpy as np

import frozen_panel as f
import index_inputs as i
import panel_inference as infer
import paired_comparisons as c
from alternative_audit import Counts
from decision_trace import need
from sealed_routes import Session
from wave_summary import ARMS

PRIVATE = "sealed25"
ORDER = ("same", "other")
PRIMARY = ("scope.json", "agreement.json", "submissions.json")
EFFECTS = ("outcomes.json", "trajectories.json", "diagnostics.json", "crossed_cells.json")


def storage(name):
    return i.home() / PRIVATE / name


def save(name, value, create):
    raw = i.pack(value)
    i.store(i.HERE / name, raw, create)
    return i.sha(raw)


def matrix(table, positions):
    return np.asarray([[x[k] for k in positions] for x in table], dtype=np.int64)


def repetition(blocks):
    result = []
    for j, block in enumerate(blocks):
        for source, g, available, rank, review, exact in block.repetitions():
            if g == 1 and source:
                continue
            result.append([j, "shared" if g == 1 else ARMS[source], g, available, rank, review, exact])
    need(len(result) == 156)
    return dict(columns=["writer", "arm", "generation", "available", "rank", "review", "entire"],
                rows=result, counts=list(map(sum, zip(*(row[3:] for row in result)))))


def ceilings(frame, values):
    estimates, divisor = frame.means(values)
    checks = []
    for cap, contrast in zip(estimates, c.TESTS, strict=True):
        impossible = (int(cap) * 200 < divisor) if contrast.threshold else int(cap) == 0
        checks.append(dict(test=contrast.name, numerator=int(cap), denominator=divisor,
                           absolute_limit=infer.number(cap, divisor), insufficient=impossible))
    return dict(pairs=len(frame.venues), venues=len(frame.partitions()), comparisons=checks)


def scope(blocks, fit, controls, pairs, layout, sink):
    """No argument for held target outcomes. Write all traces and return their commitments."""
    need(len(blocks) == 12 and len(pairs) == 226 and tuple(layout) == ORDER)
    worker = Session(fit, controls)
    records, limits = [], []
    counts = {name: Counts() for name in ORDER}
    for b, block in enumerate(blocks):
        cap = {}
        case = {}
        for name, (positions, _) in layout.items():
            for k in positions:
                need(k not in case and k in pairs)
                paths = worker.evaluate(block, *pairs[k])
                counts[name].before(paths)
                cap[k] = paths.limits
                case[k] = paths.archive()
        need(set(case) == set(pairs))
        evidence = i.pack([case[k] for k in sorted(case)])
        sink(b, evidence)
        records.append(i.sha(evidence))
        limits.append(cap)
    report = {name: ceilings(frame, matrix(limits, positions))
              for name, (positions, frame) in layout.items()}
    agree = {name: tally.export(True) for name, tally in counts.items()}
    return records, (report, agree, repetition(blocks))


def process(key, create):
    if create:
        f.h.client.a.clear((f.ROUTES, f.REVIEW, f.ENDPOINT, f.FINAL, f.label_path("endpoints"),
                            *(i.HERE / k for k in PRIMARY), storage("root").parent))
        support = key
    else:
        support = f.document(f.ROUTES, key)["support"]
    prepared = f.support_inputs(support)
    if create:
        storage("root").parent.mkdir(mode=0o700)

    def sink(block, evidence):
        i.store(storage(f"writer-{block:02}.json"), evidence, create)
        print("checked choices", block, i.sha(evidence), flush=True)

    records, groups = scope(*prepared, sink)
    public = {name: save(name, data, create) for name, data in zip(PRIMARY, groups, strict=True)}
    report = dict(support=support, digests=records, public=public, pairs=226, writers=12,
                  cases=len(records) * 226, selections=189, unit=c.UNITS)
    i.store(f.ROUTES, i.pack(report), create)
    print("choices", i.sha(i.pack(report)), flush=True)


def directions(values):
    x = np.asarray(values).reshape(-1, len(c.TESTS))
    return [{"positive": int((v > 0).sum()), "zero": int((v == 0).sum()),
             "negative": int((v < 0).sum())} for v in x.T]


def counted(frame, effects, paths):
    """One table includes all endpoint cells and both sample definitions."""
    result, draws = infer.analyze(frame, effects)
    cells, unit = frame.cells(effects)
    types = dict(pairs=directions(effects), writers=directions(cells.sum(axis=1)),
                 journals=directions(cells.sum(axis=0)))
    for n, row in enumerate(result["rows"]):
        row["directions"] = {name: records[n] for name, records in types.items()}
    names = sorted(paths[0][0])
    curves = np.asarray([[[v[key] for key in names] for v in block] for block in paths], dtype=np.int64)
    means = []
    for limited in (False, True):
        total, base = frame.means(curves, limited)
        means.append((list(map(int, total)), base))
    totals = []
    for n, (metric, arm, g) in enumerate(names):
        scores = [infer.number(a[n], den) for a, den in means]
        totals.append((metric, ARMS[arm], g, *scores))
    alt, alt_unit = frame.cells(effects, True)
    public_cells = dict(columns=list(c.NAMES), primary=cells.tolist(), primary_unit=unit,
                        sensitivity=alt.tolist(), sensitivity_unit=alt_unit)
    return result, draws, totals, public_cells


def summarized(book, target):
    values, measures = c.examine(book, target)
    for metric, arm, g in list(measures):
        if metric == "F" or metric.startswith(("F.", "F*", "F+")):
            masked = "Z" + metric[1:]
            measures["L" + metric[1:], arm, g] = measures[metric, arm, g] - measures[masked, arm, g]
    return values, measures


def after(inputs, targets, stated, sink):
    """Regenerate all submitted choices without outcome input, then grade against their seals."""
    blocks, fit, controls, pairs, layout = inputs
    need(len(blocks) == 12 and set(pairs) == set(targets) and len(pairs) == 226)
    need(len(stated) == 12 and tuple(layout) == ORDER)
    worker = Session(fit, controls)
    tallies = {k: Counts() for k in ORDER}
    effects, curves = [], []
    for b, block in enumerate(blocks):
        by_pair = {k: worker.evaluate(block, *pairs[k]) for k in sorted(pairs)}
        digest = i.sha(i.pack([paths.archive() for paths in by_pair.values()]))
        need(stated[b] == digest, "decision mismatch")
        results, history = {}, {}
        for name, (positions, _) in layout.items():
            for k in positions:
                need(k not in results)
                paths = by_pair[k]
                tallies[name].after(paths, targets[k])
                results[k], history[k] = summarized(paths.book, targets[k])
        need(set(results) == set(pairs))
        effects.append(results)
        curves.append(history)
        del by_pair
        print("graded frozen writer", b, digest, flush=True)
    summaries, series, decisions, cells, digests = {}, {}, {}, {}, {}
    for name, (positions, frame) in layout.items():
        observed = matrix(effects, positions)
        draws_on = [[writer[n] for n in positions] for writer in curves]
        summary, draws, rows, contents = counted(frame, observed, draws_on)
        summaries[name] = summary
        cells[name] = contents
        series[name] = rows
        decisions[name] = tallies[name].export(False)
        labels = Counter(targets[n].bit_count() for n in positions)
        summary["target_hits"] = sorted(labels.items())
        summary["empty_targets"] = labels[0]
        digests[name] = {}
        for kind, data in zip(infer.VARIATION, draws, strict=True):
            stream = data.astype("<i8").tobytes(order="C")
            sink(name, kind, stream)
            digests[name][kind] = i.sha(stream)
    joint = dict(assessments=summaries, judgments=infer.judge(list(summaries.values())),
                 empty_targets=sum(not x for x in targets.values()), unit=c.UNITS,
                 draws=infer.DRAWS, percentiles=list(infer.ORDER))
    history = dict(columns=["metric", "arm", "generation", "precision_or_difference", "sensitivity"],
                   panels=series)
    return digests, (joint, history, decisions, cells)


def route_seal(key):
    seal = f.document(f.ROUTES, key)
    need(set(seal["public"]) == set(PRIMARY) and seal["pairs"] == 226 and seal["writers"] == 12)
    need(seal["cases"] == 2712 and seal["selections"] == 189 and seal["unit"] == 384)
    need(len(seal["digests"]) == 12)
    for name, digest in seal["public"].items():
        i.read(i.HERE / name, digest)
    return seal


def finish(key, create):
    if create:
        f.h.client.a.clear((f.FINAL, *(i.HERE / k for k in EFFECTS),
                            *(storage(a + "-" + v + ".bin") for a in ORDER for v in infer.VARIATION)))
        accepted = key
    else:
        accepted = f.document(f.FINAL, key)["targets"]
    route, targets = f.targets(accepted)
    submitted = route_seal(route)
    material = f.support_inputs(submitted["support"])
    for b, digest in enumerate(submitted["digests"]):
        i.read(storage(f"writer-{b:02}.json"), digest)

    def sink(panel, kind, stream):
        i.store(storage(panel + "-" + kind + ".bin"), stream, create)

    digests, outputs = after(material, targets, submitted["digests"], sink)
    public = {name: save(name, data, create) for name, data in zip(EFFECTS, outputs, strict=True)}
    report = dict(targets=accepted, decisions=route, public=public, arrays=digests)
    i.store(f.FINAL, i.pack(report), create)
    print("results", i.sha(i.pack(report)), "criteria", outputs[0]["judgments"], flush=True)


def run(args):
    modes = {"--record-choices": (process, True), "--check-choices": (process, False),
             "--record-outcomes": (finish, True), "--check-outcomes": (finish, False)}
    need(len(args) == 2 and args[0] in modes and f.h.client.a.hexadecimal(args[1]))
    fn, create = modes[args[0]]
    fn(args[1], create)


if __name__ == "__main__":
    run(sys.argv[1:])
