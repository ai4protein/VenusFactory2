"""Observe the later revision flags only after an independent replay and file check."""
from __future__ import annotations

from datetime import date
from hashlib import sha256
import os
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import source as s
from source import AREA, SUBJECTS, encoded, require, sha
from study_runtime import editions as e, SERIES
import alert_protocol as protocol
import alert_inputs as inputs
import alert_paths
import alert_ledger as ledger
import alert_aggregate as aggregate
import baselines
import calendar_roles as dates
import routing
import usage


DESIGN = AREA/"evaluation.lock"
PREDICTED = AREA/"prediction.lock"
CHECKED = AREA/"replay.lock"
SCORED = AREA/"outcomes.lock"
METHODS = ("EVALUATION.md", "alert_inputs.py", "alert_paths.py", "alert_ledger.py", "alert_aggregate.py",
           "alert_evaluate.py", "test_alert_paths.py", "test_alert_aggregate.py", "test_alert_evaluate.py",
           "rehearse_alerts.py", "rehearsal_followup.json")
EARLIER = ("terminal_paths.py", "verify_terminal.py", "forecast_ledger.py", "observation_response.py",
           "terminal_cost.py", "verify_cost.py")


class Boundary:
    """Deny access within the current archive except for the necessary phase inputs."""
    def __init__(self, folder, phase):
        s.check_directory(folder)
        require(phase in ("bind", "project", "replay", "score"))
        self.root = folder
        self.files = set()
        if phase != "bind":
            names = ("eligibility.json", "partitions.json", "teaching.local", "support.local", "forecasts.jsonl")
            self.files.update(folder/name for name in names)
        self.can_score = phase == "score"

    def __call__(self, event, args):
        e.offline(event, args)
        if event == "open" and isinstance(args[0], (str, bytes, os.PathLike)):
            path = Path(os.path.abspath(os.fsdecode(args[0])))
            if path.is_relative_to(self.root) and (path not in self.files or path.resolve() != path):
                raise PermissionError("unavailable study input")

    def unlock(self, projection):
        require(self.can_score and self.root/"targets.local" not in self.files)
        path = self.root/"forecasts.jsonl"
        require(path.resolve() == path and path.stat().st_size == projection["bytes"])
        digest = sha256()
        with path.open("rb") as stream:
            while block := stream.read(1024*1024):
                digest.update(block)
        require(digest.hexdigest() == projection["digest"], "prior forecasts changed")
        self.files.add(self.root/"targets.local")


def paths():
    return {(f, kind): AREA/f"{f}_{kind}.csv" for f in SUBJECTS for kind in ("months", "changes")}


def check_closure(design, last):
    settings = protocol.locked(design)
    programs, _ = usage.earlier(6, design, last, settings)
    require(len(programs) == 153 and all(r["usage"]["total_tokens"] is not None for r in programs))
    alert_paths.histories(programs)
    summary = s.read(AREA/"rehearsal_followup.json")
    require(summary["synthetic"] is True and summary["requests"] == 0 and summary["independent"] is True)
    require(summary["targets"] == 600 and summary["histories"] == 91800)
    info = s.read(AREA/"partitions.json", settings["partition"])
    eligibility = s.read(AREA/"eligibility.json", info["eligibility"])
    limits = eligibility["allocation"]["evaluation"]
    constants = dict(design=design, last=last, admission=settings["admission"], split=settings["partition"],
                     forecast_inputs=info["contents"]["support.local"],
                     held_dates=info["contents"]["targets.local"], authors=ledger.describe(programs),
                     targets={k: v["targets"] for k, v in limits.items()},
                     files=e.ledger([*(AREA/k for k in METHODS), *(SERIES/k for k in EARLIER)]))
    return constants, programs, limits


def verified(key):
    binding = s.read(DESIGN, routing.digest(key))
    material = check_closure(binding["design"], binding["last"])
    require(binding == material[0])
    return material


def cases(root, binding, limits):
    report, data = baselines.develop(root, binding["split"])
    require(report["admitted"] and sha(encoded(report)) == binding["admission"])
    split = s.read(AREA/"partitions.json", binding["split"])
    teaching = s.read(root/"teaching.local", split["contents"]["teaching.local"])
    earlier = inputs.teaching_ids(teaching)
    controls = s.read(root/"support.local", binding["forecast_inputs"])
    test = inputs.subjects(controls, earlier, data[2], limits)
    require(len(test) == sum(binding["targets"].values()))
    return test, controls["features"]


def build(root, key, create, workers):
    binding, writers, limits = verified(key)
    series, _ = cases(root, binding, limits)
    path = root/"forecasts.jsonl"
    proof = ledger.freeze(path, series, writers, create=create, workers=workers)
    require(proof["receipts"] == binding["authors"])
    for field, n in binding["targets"].items():
        require(proof["by_field"][field]["targets"] == n)
    return dict(evaluation=key, projection=proof)


def flags(rows, opening, records):
    require(set(records) == {x.key for x in rows} and len(rows) == len(records))
    result = []
    for item in rows:
        sides = records[item.key]
        first = sides[0]
        require(first == [1, *opening[item.key][:2]] and first[1] == item.field)
        when = date.fromisoformat(first[2])
        require(12*(when.year-2022)+when.month-7 == item.period)
        label = dates.flag(sides)
        again = 0
        for number, group, issued in sides:
            delta = date.fromisoformat(issued).toordinal()-when.toordinal()
            if number == 2 and group == item.field and 0 <= delta <= 180:
                again = 1
        require(again == label)
        result.append(label)
    return result


def certified(key):
    stamp = s.read(CHECKED, routing.digest(key))
    projections = s.read(PREDICTED, stamp["prediction"])
    require(stamp["matched"] is True and stamp["proof"] == projections)
    binding, writers, limits = verified(projections["evaluation"])
    check = projections["projection"]
    require(check["receipts"] == ledger.describe(writers))
    for field in SUBJECTS:
        require(check["by_field"][field]["targets"] == limits[field]["targets"])
    return binding, limits, check


def evaluate(guard, key, create):
    binding, limits, proof = certified(key)
    root = guard.root
    cohort, initial = cases(root, binding, limits)
    guard.unlock(proof)
    y = flags(cohort, initial, s.read(root/"targets.local", binding["held_dates"]))
    order = [(x.field, x.number, x.period) for x in cohort]
    path = root/"forecasts.jsonl"
    results = aggregate.accumulate(ledger.previous.stream(path), y, order)
    hashes, counts = {}, {}
    destination = paths()
    for field in SUBJECTS:
        series = results[field]
        main, detail = aggregate.export(field, series)
        require(aggregate.parse(field, main, detail) == series)
        observed = {aggregate.month(i): r["fixed"]["n"] for i, (r, _) in enumerate(series) if r["fixed"]["n"]}
        require(observed == limits[field]["months"])
        summary = aggregate.total(series)[0]["fixed"]
        counts[field] = dict(n=summary["n"], events=summary["events"])
        for name, bits in (("months", main), ("changes", detail)):
            file = destination[field, name]
            if create:
                e.put(file, bits)
            require(e.read(file) == bits)
            hashes[file.name] = sha(bits)
    return dict(replay=key, totals=counts, labels=sha(encoded(y)), statistics=hashes)


def protected(phase, guard, create, keys, workers):
    barriers = {"bind": DESIGN, "project": PREDICTED, "replay": CHECKED, "score": SCORED}
    file = barriers[phase]
    if create:
        order = list(barriers)
        downstream = [barriers[v] for v in order[order.index(phase):]]
        if phase in ("bind", "project"):
            downstream.append(guard.root/"forecasts.jsonl")
        for artifact in (*downstream, *paths().values()):
            require(not artifact.exists() and not artifact.is_symlink(), "previous result or partial record")
    if phase == "bind":
        data = check_closure(*keys)[0]
    elif phase == "project":
        data = build(guard.root, keys[0], create, workers)
    elif phase == "replay":
        prior = s.read(PREDICTED, keys[0])
        again = build(guard.root, prior["evaluation"], False, workers)
        require(prior == again)
        data = dict(prediction=keys[0], matched=True, proof=again)
    else:
        data = evaluate(guard, keys[0], create)
    return protocol.save(file, data, create)


def run(args):
    require(__debug__ and len(args) in (4, 5))
    phase, mode, width, *keys = args
    require(mode in ("--record", "--check") and width in tuple("123456"))
    require(len(keys) == (2 if phase == "bind" else 1))
    for k in keys:
        routing.digest(k)
    fence = Boundary(protocol.home(), phase)
    sys.addaudithook(fence)
    for name in ("targets.local", "pages/complete.json", "roster.local", "messages_g5.json"):
        try:
            fence("open", (str(fence.root/name), "r", os.O_RDONLY))
        except PermissionError:
            continue
        raise RuntimeError("study input visible too early")
    result = protected(phase, fence, mode == "--record", keys, int(width))
    print(phase, result)


if __name__ == "__main__":
    run(sys.argv[1:])
