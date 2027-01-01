"""Independent, paired comparisons from sealed numerical paths. No choice is recomputed."""
from collections import Counter, defaultdict
from itertools import islice
import sys

import numpy as np

from archive_client import HERE, document, need, pack, put
import assessment_inputs as source
import choice_archive as archive
import paired_edits as trial
import read_effects as public

NAMES = trial.NAMES
CORE = (*trial.terms.DIRECT, *trial.terms.BASELINES, *trial.terms.ERRORS, "L1", "L2")
EXTRA = ("review_by_latest", "review_initial", "edit1_gain", "edit2_gain", "native_gain",
         *("common_" + str(t) for t in range(1, 6)), *("active_" + str(t) for t in range(1, 6)))
COLUMNS = CORE + EXTRA


def row(data, truth):
    """In addition to the primary scores, preserve all five common and active rankings."""
    item = trial.graded(data, truth)
    base = data["common"]
    counts = trial.quality.hits(base["picks"], truth)
    earlier = trial.quality.held(base, base["votes"], truth)
    fixed = sum(d.chosen for d in earlier)
    totals = []
    for arm in NAMES:
        observed = item["values"][arm]
        policy = data["edits"][arm]
        actual = trial.first.actual_picks(base["picks"], policy["offers"])
        choices = trial.quality.hits(actual, truth)
        last = choices[policy["routes"]["fixed"][-1][2]] * 5
        native = [choices[state[2]] * 5 for state in policy["routes"]["native"]]
        need(observed["N"] == native[-1] and observed["static"] == counts[0] * 5)
        need(observed["D2"] == observed["D1"] or policy["offers"][1] is not None)
        plain = [observed[k] for k in CORE]
        gains = [observed[k] - counts[0] * 5 for k in ("D1", "D2", "N")]
        totals.append([*plain, last, fixed, *gains, *(n * 5 for n in counts[1:]), *native])
    return totals, item


def nested(values):
    need(len(values) == len(NAMES) * len(COLUMNS))
    block = len(COLUMNS)
    return {k: dict(zip(COLUMNS, values[j * block:(j + 1) * block], strict=True))
            for j, k in enumerate(NAMES)}


def equal_inputs(design, writers):
    # Each writing block is retained, including equal requests and failed edits.
    out = []
    for test in design["pairs"]:
        a, b = test["left"], test["right"]
        idx, k = test["block"], str(test["edit"])
        scores = writers[idx]
        change = {m: scores[b][m] - scores[a][m] for m in ("D" + k, "J" + k, "L" + k, "N")}
        out.append(dict(block=idx, edit=int(k), left=a, right=b, examples=test["examples"],
                        same_request=test["same_request"], same_other_fields=test["same_other_fields"],
                        outputs=test["outputs"], right_minus_left=change))
    need(len(out) == 864)
    return out


def report(frame, ids, matches, data, design, limits, progress=False):
    comparisons = np.empty((12, len(ids), 60), dtype="int64")
    curves = np.empty((12, len(ids), len(NAMES), len(COLUMNS)), dtype="int64")
    transitions = defaultdict(Counter)
    errors = {a: defaultdict(Counter) for a in NAMES}
    witnesses = Counter()
    for i, (expected, (idx, records)) in enumerate(zip(ids, data, strict=True)):
        need(idx == expected and len(records) == 12)
        truth = matches[expected]
        witnesses[truth.bit_count()] += 1
        for b, entry in enumerate(records):
            fields, result = row(entry, truth)
            comparisons[b, i] = result["contrasts"]
            curves[b, i] = fields
            for category, record in result["changes"].items():
                transitions[category].update(record)
            for arm, tables in result["errors"].items():
                for key, counter in tables.items():
                    errors[arm][key].update(counter)
        trial.within(comparisons[:, i].tolist(), trial.extremes(records))
        if progress and (i + 1 == len(ids) or (i + 1) % 100 == 0):
            print(frame.endpoint, "scored", i + 1, "of", len(ids), flush=True)
    expanded = curves.reshape(12, len(ids), -1)
    def group(values, reduced=False):
        return nested(trial.stats.points(frame.means(values, reduced)))
    writers = [group(expanded[j:j+1]) for j in range(12)]
    population = dict(all=group(expanded), no_shared_author=group(expanded, True))
    stats, digest = trial.infer(frame, comparisons)
    for test in stats["tests"]:
        if test["group"] == "errors":
            continue
        bound = limits[test["name"]]
        need(bound["low"] <= test["estimate"] <= bound["high"])
        need(abs(test["no_shared_author"]) <= bound["reduced_high"])
    summary = dict(audit=digest, cells=12 * len(ids), counts={str(k): v for k, v in witnesses.items()},
                   means=population, errors=errors, changes=transitions, matched_inputs=equal_inputs(design, writers),
                   writers=writers)
    return summary, stats, public.encode(frame, comparisons)


def summaries(frames, matches, data, assignment, opportunities, progress=False):
    groups, observed, cases = {}, [], {}
    need(set(matches) == {i for ids, _ in frames.values() for i in ids})
    for name, (ids, frame) in frames.items():
        need(frame.endpoint == name)
        item, result, table = report(frame, ids, matches, islice(data, len(ids)), assignment,
                                     opportunities[name]["limits"], progress)
        groups[name] = item
        observed.append(result)
        cases[name] = table
    need(next(data, None) is None)
    estimates = dict(panels=observed, conclusion=trial.stats.joint(observed, assignment["possible"]))
    files = {public.CELLS[name]: pack(data) for name, data in cases.items()}
    files.update({"changes.json": pack(groups), "estimates.json": pack(estimates),
                  "contrasts.csv": public.effects(observed), "means.csv": public.means(groups),
                  "decisions.csv": public.decisions(groups)})
    need(set(files) == set(public.FILES))
    return files, estimates["conclusion"]


def run(args):
    need(len(args) == 2 and args[0] in ("--record", "--check"))
    create, key = args[0] == "--record", args[1]
    if create:
        need(not any(k.exists() for k in (source.RESULTS, *(HERE / v for v in public.FILES))))
    held = document(source.TARGET, key)
    need(held["role"] == "target" and held["independent"] is True)
    frozen = archive.confirmed(held["previous"])
    origin = document(source.CHECKED, held["previous"])["decisions"]
    check, plan = source.available(frozen["support"])
    need(held["measurement"] == check["measurement"] and plan["count"] == held["n"])
    matches = source.marked(document(source.labels("target"), held["labels"]), held["n"], "target")
    records = document(source.VIEW.STATUS, plan["positions"])
    panels = source.frames(document(source.VIEW.private("groups"), records["data"]["groups"]))
    assignment = document(source.enrollment.TABLE, plan["assignment"])
    opportunities = document(archive.PATH, frozen["agreement"])["endpoints"]
    files, conclusion = summaries(panels, matches, archive.restore(frozen), assignment, opportunities, True)
    pins = {k: put(HERE / k, item, create) for k, item in files.items()}
    body = dict(outcomes=key, decisions=origin, assignment=plan["assignment"], public=pins)
    print("group decisions", conclusion)
    print("comparison archive", put(source.RESULTS, pack(body), create))


if __name__ == "__main__":
    run(sys.argv[1:])
