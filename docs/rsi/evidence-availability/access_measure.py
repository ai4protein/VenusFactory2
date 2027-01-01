"""Score complete, verified paths. No decisions can change in this phase."""
from collections import Counter
import csv
import io
import sys

import access_actions as actions
import access_archive as archive
import access_assessment as release
import access_score as score
import access_recompute as reader
from availability import HERE, need, pack, put

LOCK = HERE/"measurements.lock"
TABLES = ("cells", "actions", "changes", "horizons")


def audit_columns(raw, groups):
    data = csv.reader(io.StringIO(raw.decode("ascii")))
    need(tuple(next(data)) == score.INDEX+score.METRICS)
    count, layout = 0, Counter()
    for row in data:
        i, block, arm, g, own, previous = row[:6]
        need(arm in ("paired", "displaced", "withheld") and own in ("0", "1") and previous in ("0", "1"))
        need(len(row) == len(score.INDEX)+len(score.METRICS))
        need(0 <= int(i) < groups and 0 <= int(block) < 12 and 1 <= int(g) <= 5)
        need(all(abs(int(v)) <= score.SCALE for v in row[6:]))
        layout[int(i), int(block), arm, int(g)] += 1
        count += 1
    need(count == len(layout) == groups*180)
    return count


def tabulate(stream, labels, profile):
    report = actions.Summary()
    rows = []
    completed = []
    for index, ((source, facts), terminal) in enumerate(zip(stream, labels, strict=True)):
        need(facts["index"] == index)
        baseline, _, series = reader.conventional(profile, source["x"], source["known"])
        need(pack(baseline) == pack(facts["reference"]))
        history = {}
        for row, chains in score.cells(facts, source, terminal, series):
            rows.append(row)
            report.note(row, chains, history)
        need(len(history) == 180 and len(rows) == (index+1)*180)
        completed.append([sum(source["known"]), sum(terminal)])
    results = report.emit(len(labels))
    results["cells"] = actions.report(score.INDEX+score.METRICS, rows)
    need(len(rows) == audit_columns(results["cells"], len(labels)))
    need(set(results) == set(TABLES))
    return results, dict(positions=len(completed), earlier=sum(v[0] for v in completed),
                         later=sum(v[1] for v in completed), cells=len(rows))


def file(kind, task):
    need(kind in TABLES and task in release.inputs.TASKS)
    return HERE/f"{kind}_{task}.csv"


def run(args):
    need(len(args) == 2 and args[0] in ("--record", "--check"))
    create, key = args[0] == "--record", args[1]
    if create:
        need(not LOCK.exists() and not any(file(a, b).exists() for a in TABLES for b in release.inputs.TASKS))
    sample, frozen, labels = release.evaluated(key, original=True)
    output = {}
    for task in release.inputs.TASKS:
        profile = sample["references"][task]
        source = archive.stream(task, sample, frozen["records"])
        results, stats = tabulate(source, labels[task], profile)
        records = {name: put(file(name, task), body, create) for name, body in results.items()}
        output[task] = dict(files=records, summary=stats)
        print("tabulated", task, stats, flush=True)
    print("measurements", put(LOCK, pack(dict(release=key, tasks=output)), create))


if __name__ == "__main__":
    run(sys.argv[1:])
