"""Deterministic mock editing, assignment, decision and inference trial with no client."""
from collections import Counter
from hashlib import sha256
import json
from random import Random
import sys

from archive_client import HERE, need, pack, put, read, sha
import edit_design as design
import message_sets as make
from test_round_schedule import teaching, simulate
import paired_edits as trial
import numpy as np

SUPPLEMENT = ("paired_edits.py", "test_full_wave.py", "test_select_evidence.py")
LOCK = HERE / "exercise.json"


def messages():
    source, controls, groups = teaching()
    state, rows = simulate(source)
    need(len(groups) == 783 and len(rows) == 216)
    log = state.release()
    assignments = log["assignments"]
    need(len(assignments) == 108)
    reports = []
    for phase, previous, receipts in (("one", None, None), ("two", "synthetic", rows[:108])):
        rebuilt = make.s.Assignments(source)
        data, audit = make.create_set(rebuilt, phase, "synthetic", previous, receipts)
        values, receipt = json.loads(data), json.loads(audit)
        need(len(values) == len(receipt["evidence"]) == 108)
        for batch in receipt["order"]:
            for k, digest in batch:
                need(state.messages[k] == values[k] and state.examples[k]["request"] == digest)
                need(pack(state.examples[k]) == pack(dict(receipt["evidence"][k], request=digest)))
        reports.append(dict(messages=sha(data), seal=sha(audit), unique=receipt["unique"],
                            lengths=[receipt["shortest"], receipt["longest"]]))
    # Reconstruct assignments without reading the schedule or numerical decisions.
    by_case = {q["case"]: q["rule"] for q in rows}
    direct = [dict(block=b, arm=a, edits=[by_case[f"rev27-{b:02}-{a}-{j}"] for j in (1, 2)])
              for b in range(12) for a in design.ARMS]
    need(direct == assignments)
    engine = trial.Replays(source.fit, controls, source.base, source.programs, assignments)
    return engine, dict(requests=reports, simulated=Counter(q["status"] for q in rows),
                        assignment=sha(pack(direct)), experience=sha(pack(state.examples)))


def example(rng):
    vectors = [[rng.randrange(1001) for _ in range(12)] for _ in range(80)]
    # Values describe no identifiable article. Both reference distributions
    # and positions come from the seeded pseudorandom generator.
    return vectors, [int(v[1] + v[2] + v[7] + rng.randrange(1000) > 2580) for v in vectors]


def assessment(engine, endpoint):
    rng = Random(81143 if endpoint == "keyword" else 81711)
    module = trial.first.t.lists
    groups = tuple(range(24)) + tuple(j % 16 for j in range(24))
    omit = tuple(j % 5 == 0 for j in range(48))
    panel = trial.stats.Panel(endpoint, groups, omit)
    results, maxima, before, after = [], [], sha256(), sha256()
    for j in range(48):
        support = module.Marked.load(*example(rng))
        features, flags = example(rng)
        data = engine.run(support, module.Document.load(features))
        need(len(data) == 12)
        before.update(pack(data))
        upper = trial.extremes(data)
        maxima.append(upper)
        truth = [0, (1 << 80) - 1][j] if j < 2 else module.flags(flags)
        scores = [trial.graded(entry, truth) for entry in data]
        after.update(pack(scores))
        effects = [score["contrasts"] for score in scores]
        trial.within(effects, upper)
        if j < 2:
            need(not any(any(row) for row in effects))
        results.append(effects)
        if (j + 1) % 12 == 0:
            print(endpoint, j + 1, "synthetic pairs")
    expected = trial.bounds(panel, maxima)
    array = np.asarray(results, dtype="int64").transpose(1, 0, 2).copy()
    stats, audit = trial.infer(panel, array)
    need(len(stats["tests"]) == 60 and len(expected) == 51)
    for row in stats["tests"]:
        if row["group"] != "errors":
            z = expected[row["name"]]
            need(z["low"] <= row["estimate"] <= z["high"])
            need(abs(row["no_shared_author"]) <= z["reduced_high"])
    return stats, dict(endpoint=endpoint, decisions=before.hexdigest(), scores=after.hexdigest(),
                       aggregate=audit, limits=sha(pack(expected)), statistics=sha(pack(stats)))


def digest():
    runner, setup = messages()
    print("216 synthetic messages and 108 assignments verified")
    samples, reports = [], []
    for endpoint in ("keyword", "title"):
        sample, record = assessment(runner, endpoint)
        samples.append(sample)
        reports.append(record)
    decision = trial.stats.joint(samples, False)
    need(not decision["sustained"] and not decision["system"])
    return dict(mock=True, calls=0, articles=0, messages=216, equal=True, independent=True,
                setup=setup, panels=reports, cells=2 * 48 * 12, comparisons=120, outcome=sha(pack(decision)),
                source={k: sha(read(HERE / k)) for k in design.CODE},
                inherited={k: sha(read(design.COMMON / k)) for k in design.INHERITED},
                supplemental={k: sha(read(HERE / k)) for k in SUPPLEMENT})


def run(args):
    need(args in (["--record"], ["--check"]))
    new = args == ["--record"]
    if new:
        need(not LOCK.exists() and not design.LOCK.exists())
    print("synthetic check", put(LOCK, pack(digest()), new))


if __name__ == "__main__":
    run(sys.argv[1:])
