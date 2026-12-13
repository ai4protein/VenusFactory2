"""Chronological Scientist study on two climate variables. No online services."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np

from .forecast import NORMAL, Forecast
from .inference import ARMS, summarize
from .observations import load, manifest
from .policy import LEARNERS, adapt, advance, founder, tape

PLAN = "c36da8b49f35e6ef167422de98b9904c2ad3c87d9509e3472785889e52fd69b8"
FILES = ("manifest.json", "history.jsonl", "adaptation.jsonl", "predictions.json", "failures.json")


def encode(obj):
    return (json.dumps(obj, allow_nan=False, sort_keys=True, separators=(",", ":")) + "\n").encode()


def write(path, obj):
    with path.open("xb") as handle:
        handle.write(encode(obj))


def sha(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def sources():
    here = Path(__file__).resolve().parent
    root = here.parents[3]
    plan = root / "docs/rsi/CLIMATE_RQ3.md"

    def digest(path):
        return hashlib.sha256(path.read_text(encoding="utf8").encode()).hexdigest()

    if digest(plan) != PLAN:
        raise ValueError("Protocol changed")
    return {p.name: digest(p) for p in sorted(here.glob("*.py"))}


def trajectory(state, task, arm, series):
    """Only the assigned historical series enters policy evolution."""
    if series.shape != (110, 12):
        raise ValueError("History must end in 2004")
    policies = [founder()]
    steps = []
    for i in range(4):
        start = i * 20
        child, trial = advance(arm, policies[-1], task, series[start : start + 50], tape(state, task, i), i)
        steps.append(trial)
        policies.append(child)
    return {"state": state, "task": task, "arm": arm, "policies": policies, "steps": steps}


def reset(lineage, series):
    if series.shape != (120, 12):
        raise ValueError("Adaptation must end in 2014")
    state, task = lineage["state"], lineage["task"]
    draws = tape(state, task, "reset")
    programs = []
    steps = []
    for policy in lineage["policies"]:
        program, trial = adapt(policy, task, series[-40:], draws)
        programs.append(program)
        steps.append(trial)
    return {"state": state, "task": task, "arm": lineage["arm"], "programs": programs, "steps": steps}


def predict(state, task, uid, series, programs):
    if series.shape != (120, 12) or programs.keys() != set(ARMS):
        raise ValueError("Invalid blind input or arms")
    window = Forecast(task, series[-30:])
    forecasts = {arm: [window.predict(p) for p in programs[arm]] for arm in ARMS}
    return {"state": state, "task": task, "division": uid, "predictions": forecasts}


def generate(plan, data, history, decisions):
    """Stream the full trails. Only program instructions cross into evaluation."""
    predictions = []
    failures = []
    for state, allocation in sorted(plan["states"].items()):
        for task in ("rain", "temp"):
            for uid in (allocation["history"], allocation["adapt"], *allocation["evaluation"]):
                values = data[task, uid]
                for year, month in np.argwhere(~np.isfinite(values)):
                    failures.append({"task": task, "division": uid, "year": int(year) + 1895, "month": int(month) + 1})
            programs = {"base": [[]] * 5, "normal": [NORMAL] * 5}
            for arm in LEARNERS:
                lineage = trajectory(state, task, arm, data[task, allocation["history"]])
                history(encode(lineage))
                adaptation = reset(lineage, data[task, allocation["adapt"]])
                decisions(encode(adaptation))
                programs[arm] = adaptation["programs"]
            for uid in allocation["evaluation"]:
                forecasts = predict(state, task, uid, data[task, uid], programs)
                for arm, series in forecasts["predictions"].items():
                    for g, p in enumerate(series):
                        if p is None:
                            failures.append(
                                {"task": task, "division": uid, "arm": arm, "generation": g, "error": "no forecast"}
                            )
                predictions.append(forecasts)
    return predictions, failures


def signature(folder):
    return {"study": "climate-rq3-v1", "plan": PLAN, "code": sources(), "sha256": {f: sha(folder / f) for f in FILES}}


def seal(inputs, folder):
    folder.mkdir(mode=0o700)
    plan = manifest(inputs)
    write(folder / "manifest.json", plan)
    data = load(inputs)
    with (folder / "history.jsonl").open("xb") as history, (folder / "adaptation.jsonl").open("xb") as decisions:
        forecasts, failures = generate(plan, data, history.write, decisions.write)
    write(folder / "predictions.json", forecasts)
    write(folder / "failures.json", failures)
    write(folder / "seal.json", signature(folder))
    return sha(folder / "seal.json")


def verify(inputs, folder, key):
    path = folder / "seal.json"
    if sha(path) != key or path.read_bytes() != encode(signature(folder)):
        raise ValueError("Incorrect digest or changed ledger, protocol or code")
    plan = manifest(inputs)
    if encode(plan) != (folder / "manifest.json").read_bytes():
        raise ValueError("Split mismatch")
    history, decisions = hashlib.sha256(), hashlib.sha256()
    forecasts, failures = generate(plan, load(inputs), history.update, decisions.update)
    for name, digest in (("history.jsonl", history), ("adaptation.jsonl", decisions)):
        if sha(folder / name) != digest.hexdigest():
            raise ValueError(f"Failed chronological replay of {name}")
    for name, value in (("predictions.json", forecasts), ("failures.json", failures)):
        if (folder / name).read_bytes() != encode(value):
            raise ValueError(f"Failed chronological replay of {name}")
    return plan, forecasts


def evaluate(plan, forecasts, data):
    indexed = {(row["task"], row["division"]): row for row in forecasts}
    expected = {(t, u) for a in plan["states"].values() for t in ("temp", "rain") for u in a["evaluation"]}
    if len(indexed) != len(forecasts) or indexed.keys() != expected:
        raise ValueError("Missing, repeated or extra evaluation task")
    rows = []
    events = []
    for state, allocation in sorted(plan["states"].items()):
        for task in ("rain", "temp"):
            losses = []
            for uid in allocation["evaluation"]:
                row = indexed[task, uid]
                series = data[task, uid]
                pred = row["predictions"]
                if row["state"] != state or series.shape != (130, 12) or pred.keys() != set(ARMS):
                    raise ValueError("Wrong state, horizon or arms")
                if any(len(v) != 5 for v in pred.values()):
                    raise ValueError("Missing checkpoint")
                window = Forecast(task, series[-40:-10])
                truth = series[-10:]
                valid = bool(np.isfinite(truth).all())
                scores = {arm: [window.loss(p, truth) for p in pred[arm]] for arm in ARMS}
                events.append(
                    {
                        "state": state,
                        "division": uid,
                        "task": task,
                        "valid_target": valid,
                        "target": truth.mean(axis=0).tolist() if valid else None,
                        "loss": scores,
                    }
                )
                losses.append([scores[arm] for arm in ARMS])
            mean = np.mean(losses, axis=0).tolist()
            rows.append(
                {
                    "state": state,
                    "region": allocation["region"],
                    "task": task,
                    "loss": dict(zip(ARMS, mean, strict=True)),
                }
            )
    return rows, events


def score(inputs, folder, key, out):
    out.mkdir(mode=0o700)
    plan, forecasts = verify(inputs, folder, key)
    if len(plan["states"]) != 45 or len(forecasts) != 498:
        raise ValueError("Incomplete experiment")
    # Evaluation labels are first parsed here. No decision has access to this result.
    rows, events = evaluate(plan, forecasts, load(inputs, reveal=True))
    write(out / "outcomes.json", events)
    write(out / "rows.json", rows)
    result = summarize(rows)
    result["seal"] = key
    write(out / "summary.json", result)
    return result
