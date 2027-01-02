"""Record the complete set of forecasts before the final outcomes may be read."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from contextlib import nullcontext
from hashlib import sha256
from itertools import islice
import json
import os

from source import require, sha, encoded, check_directory, SUBJECTS
import alert_paths
import forecast_ledger as previous


def describe(attempts):
    names = [(r["case"], r["rule"]) for r in attempts]
    status = Counter(r["status"] for r in attempts)
    require(sum(status.values()) == 153 and set(status) <= {"valid", "invalid_expression"})
    return dict(slots=len(names), statuses=dict(status), code=sha(encoded(names)))


def fresh(items):
    case, versions, backup = items
    record = alert_paths.project(case, versions)
    alert_paths.verify(case, backup, record)
    return encoded(record)


def check(items):
    case, backup, record = items
    alert_paths.verify(case, backup, record)
    return encoded(record)


def records(executor, path, cases, versions, backup, create):
    if create:
        for start in range(0, len(cases), 12):
            chunk = cases[start:start+12]
            yield from executor(fresh, [(case, versions, backup) for case in chunk])
    else:
        data = zip(cases, previous.stream(path), strict=True)
        while group := list(islice(data, 12)):
            items = [(case, backup, row) for case, (row, _) in group]
            for (_, (_, raw)), verified in zip(group, executor(check, items), strict=True):
                require(raw == verified, "noncanonical record")
                yield raw


def freeze(path, cases, public, *, create, workers=1):
    require(type(create) is bool and type(workers) is int and 1 <= workers <= 6)
    check_directory(path.parent)
    require(path.resolve() == path and not path.is_symlink())
    require(not path.exists() if create else path.is_file())
    versions, backup = alert_paths.histories(public)
    counter = {s: Counter() for s in SUBJECTS}
    size, digest = 0, sha256()
    runner = ProcessPoolExecutor(max_workers=workers) if workers > 1 else nullcontext()
    with (runner as pool, path.open("xb") if create else nullcontext() as f):
        execute = map if pool is None else pool.map
        feed = records(execute, path, cases, versions, backup, create)
        for case, raw in zip(cases, feed, strict=True):
            require(0 < len(raw) <= 1024*1024)
            if create:
                require(f.write(raw) == len(raw))
            data = json.loads(raw)
            number = counter[case.field]
            require(number["targets"] == case.number and data["subject"] == case.field)
            previous.add(number, data)
            for r in data["programs"].values():
                number["patterns"] += len(r["patterns"])
            size += len(raw)
            digest.update(raw)
        if create:
            f.flush()
            os.fsync(f.fileno())
    require(size == path.stat().st_size)
    for field in SUBJECTS:
        n = counter[field]
        require(n["targets"] > 0 and n["histories"] == 153*n["targets"])
        require(n["forecasts"] == 12*n["histories"] and n["patterns"] == 16*n["histories"])
        require(n["trajectories"] == 9*n["histories"] and n["decisions"] == 4*n["trajectories"])
        require(n["decisions"] <= n["available"] <= 3*n["decisions"])
    return dict(digest=digest.hexdigest(), bytes=size, by_field=counter, receipts=describe(public))
