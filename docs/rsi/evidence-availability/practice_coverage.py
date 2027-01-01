"""Run the numerical release at study dimensions with generated data only. No client or retrieval."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from availability import HERE, home, need, pack, read, sha
from access_archive import generate, replay, stream
from access_inputs import TASKS, DEVELOPMENT, controls, targets
import access_assessment as phase
import access_recompute as replay_rules
import access_measure as measurements
import access_statistics as estimates
import verify_access_score as check
import verify_access_statistics as second
from test_access_choices import simulated
from test_forecasts import data

COUNTS = dict(fit=40, fit_text=66, wave1=20, wave2=21, wave3=20, wave4=20, supplements=82, text=133)


def examples(sizes):
    result = {}
    for i, name in enumerate(DEVELOPMENT):
        collection = data(481+i, sizes[name])
        result[name] = [[[[*x.values, x.band], b] for x, b in zip(inputs, y, strict=True)]
                        for inputs, y in collection]
    inventory = dict(sample=dict(sizes=sizes))
    fits = controls(result, inventory)
    projections = {k: r.describe() for k, r in fits.items()}
    groups = {}
    for i, name in enumerate(TASKS):
        groups[name] = []
        for j, (records, bits) in enumerate(data(1901+i, sizes[name])):
            groups[name].append(dict(x=[[*x.values, x.band] for x in records], known=list(bits[:4]),
                                     previous=bool(j % 4 or (i == 0)), own=bool(j % 5 == 0)))
    return json.loads(pack(dict(tasks=groups, references=projections, development=result))), fits


def later(sizes):
    return {k: [list(y[4:]) for _, y in data(1901+i, sizes[k])] for i, k in enumerate(TASKS)}


def run(sizes, repetitions):
    source = {k: sha(read(HERE/k)) for k in phase.SOURCES}
    programs = simulated(949)
    sample, fits = examples(sizes)
    summary = dict(synthetic=True, calls=0, citations=0, code=sha(pack(source)), repetitions=repetitions)
    with TemporaryDirectory(dir=home(), prefix="generated-") as tmp:
        folder = Path(tmp).resolve()/"cases"
        records, counts = generate(folder, sample, fits, programs, True)
        need(replay(folder, sample, programs, records) == counts)
        labels = targets(later(sizes), sample)
        for task in TASKS:
            profile = sample["references"][task]
            with patch("access_archive.directory", return_value=folder):
                files, counts = measurements.tabulate(stream(task, sample, records), labels[task], profile)
            n = check.verify(files, sample["tasks"][task], labels[task], profile,
                             replay_rules.programs(programs), records[task])
            need(n == counts["cells"] == 180*sizes[task])
            arrays, flags = estimates.load(files["cells"], sizes[task])
            rows, facts = estimates.calculate(task, arrays, flags, n=repetitions)
            sheet = estimates.report(estimates.FIELDS, rows)
            means = estimates.report(("task", "arm", "generation", *estimates.METRICS),
                                     estimates.means(task, arrays))
            tables, status = second.extract(files["cells"], sizes[task], list(check.rows(means)))
            verified = second.confirm(facts, list(check.rows(sheet)), tables, status, repeat=True)
            need(verified == facts["families"])
            summary[task] = dict(cells=n, rows=len(rows), facts=sha(pack(facts)),
                                 tables={name: sha(payload) for name, payload in files.items()})
            print("simulated", task, n, "replayed", len(rows), "resamples each", repetitions, flush=True)
    return summary


if __name__ == "__main__":
    need(len(sys.argv) == 2 and sys.argv[1] in ("--small", "--full"))
    full = sys.argv[1] == "--full"
    report = run(COUNTS if full else dict(COUNTS, supplements=2, text=2), 50000 if full else 1037)
    print("mock only, no calls or publications", sha(pack(report)))
