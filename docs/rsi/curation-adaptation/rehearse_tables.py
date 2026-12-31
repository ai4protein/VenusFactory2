"""Exercise the public and restricted readers on synthetic records in an empty directory."""
from contextlib import ExitStack
from dataclasses import replace
import os
from pathlib import Path
from random import Random
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

import analysis_tables as t
import article_bounds as b
import assess_panels as a
import list_changes as delta
import simulation
import verify_usage as v


def write(path, data):
    raw = v.encode(data)
    with path.open("xb") as stream:
        v.check(stream.write(raw) == len(raw))
    return v.digest(raw)


def frame():
    blocks, fit, controls, pairs, old = simulation.example()
    groups = [[None]] * 226 + [["teaching", 104 + (j % 57), "mock", False] for j in range(75)]
    layout = {}
    for name, (ids, sample) in old.items():
        k, offset = (15, 0) if name == "same" else (5, 49)
        new = replace(sample, overlaps=tuple(j < k for j in range(len(ids))))
        for key, v0, tag in zip(ids, new.venues, new.overlaps, strict=True):
            groups[key] = [name, v0 + offset, "mock", tag]
        layout[name] = ids, new
    return groups, (blocks, fit, controls, pairs, layout)


def work(root, stack):
    expected = v.artifact("simulation.json", "a9de018025d595422dfc014424a654d6d21c708bb700e1f13455afbefb273085")
    site, folder = root / "public", root / "index25"
    site.mkdir()
    (folder / "sealed25").mkdir(parents=True)
    for module in (v, t, b, delta):
        stack.enter_context(patch.object(module, "ROOT", site))
    stack.enter_context(patch.dict(os.environ, VF2_AUDIT_AUX=str(root)))
    groups, data = frame()
    key = write(folder / "word_shapes_groups.json", groups)
    features = write(site / "features.lock", {"panels": {"groups": key}})
    stack.enter_context(patch.object(b, "FEATURES", features))
    support = write(site / "support.lock", dict(features=features, role="observations"))

    def sink(writer, raw):
        path = folder / "sealed25" / f"writer-{writer:02}.json"
        with path.open("xb") as stream:
            v.check(stream.write(raw) == len(raw))

    commits, parts = a.scope(*data, sink)

    before = {name: write(site / name, part) for name, part in zip(a.PRIMARY, parts, strict=True)}
    inputs = dict(support=support, digests=commits, public=before, pairs=226, writers=12,
                  cases=2712, selections=189, unit=384)
    routes = write(site / "routes.lock", inputs)
    # The separate code-path comparison on these synthetic paths is sealed in simulation.json.
    v.check(commits == expected["choices"] == expected["independent"])
    review = write(site / "review.lock", dict(routes=routes, identical=True, episodes=2712, verified=2712,
                   paths_per_case=189, turns=5, bounds=2712 * 32, checked_digests=commits))
    t.run(["--record-scope", review])
    b.run(["--record", review])
    delta.run(["--record-scope", review])

    rng = Random(528022)
    truth = {n: 0 if n % 23 == 0 else rng.getrandbits(80) for n in range(226)}
    values = {str(k): {"target": [(y >> p) & 1 for p in range(80)]} for k, y in truth.items()}
    lock = write(folder / "endpoints_labels.json", values)
    target = write(site / "target.lock", dict(prior=review, role="endpoints", articles=226, sha256=lock))
    arrays, outcomes = a.after(data, truth, commits, lambda *_: None)
    after = {name: write(site / name, part) for name, part in zip(a.EFFECTS, outcomes, strict=True)}
    result = write(site / "results.lock", dict(targets=target, decisions=routes, public=after, arrays=arrays))
    t.run(["--record", result])
    delta.run(["--record", result])
    t.run(["--check-scope", review])
    t.run(["--check", result])
    b.run(["--check", review])
    delta.run(["--check-scope", review])
    delta.run(["--check", result])
    outputs = {p.name: v.digest(p.read_bytes()) for p in site.glob("*.csv")}
    v.check(len(outputs) == 12)
    print("artificial article pairs 226, grouped tables 12, model calls 0", v.digest(v.encode(outputs)))


def run():
    v.check(len(sys.argv) == 1)
    with TemporaryDirectory() as folder, ExitStack() as stack:
        work(Path(folder).resolve(), stack)


if __name__ == "__main__":
    run()
