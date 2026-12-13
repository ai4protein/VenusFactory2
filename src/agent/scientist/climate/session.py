"""Append-only local Scientist weather history, independent of the locked evaluation."""

from __future__ import annotations

import json

import numpy as np

from .forecast import Forecast
from .policy import adapt, advance, founder, tape
from .study import encode, sha, write


def _block(block, years):
    if not isinstance(block, dict) or set(block) != {"first_year", "values", "task", "division"}:
        raise ValueError("Provide the division, variable, first year and monthly values")
    uid = block["division"]
    if type(uid) is not str or not uid.isascii() or not uid.isdigit() or len(uid) != 4:
        raise ValueError("Expected a four-digit climate division")
    if block["task"] not in ("temp", "rain") or type(block["first_year"]) is not int:
        raise ValueError("Invalid task or year")
    values = np.asarray(block["values"])
    if values.shape != (years, 12) or values.dtype.kind not in "iuf" or not np.isfinite(values).all():
        raise ValueError(f"Expected {years} complete years of numeric monthly values")
    if block["task"] == "rain" and np.min(values) < 0:
        raise ValueError("Negative precipitation")
    return values.astype(float)


def _extend(record, block):
    years = _block(block, 50)
    prior = record["episodes"]
    task = block["task"]
    uid = block["division"]
    if prior:
        previous = prior[-1]["block"]
        if (task, uid) != (previous["task"], previous["division"]):
            raise ValueError("History cannot switch series")
        if block["first_year"] != previous["first_year"] + 20 or previous["values"][20:] != block["values"][:30]:
            raise ValueError("The next two decades must follow the existing history")
    g = len(prior)
    policy, trial = advance("adaptive", record["policy"], task, years, tape(uid[:2], task, g), g)
    return {"version": 1, "episodes": [*prior, {"block": block, "trace": trial}], "policy": policy}


def restore(checkpoint, key):
    if sha(checkpoint) != key:
        raise ValueError("Checkpoint digest mismatch")
    record = {"version": 1, "episodes": [], "policy": founder()}
    for step in json.loads(checkpoint.read_bytes())["episodes"]:
        record = _extend(record, step["block"])
    if not record["episodes"] or encode(record) != checkpoint.read_bytes():
        raise ValueError("Policy cannot be reproduced from prior decisions")
    return record


def learn_file(source, out, checkpoint=None, key=None):
    """One new historical episode per invocation. Never alter its parent."""
    if (checkpoint is None) != (key is None):
        raise ValueError("Supply both parent file and checksum")
    record = restore(checkpoint, key) if checkpoint else {"version": 1, "episodes": [], "policy": founder()}
    child = _extend(record, json.loads(source.read_bytes()))
    write(out, child)
    return sha(out)


def apply_file(checkpoint, key, adaptation, context, out):
    """Select a new program on labelled adaptation data and forecast another division."""
    record = restore(checkpoint, key)
    previous = record["episodes"][-1]["block"]
    a = json.loads(adaptation.read_bytes())
    b = json.loads(context.read_bytes())
    labels, years = _block(a, 40), _block(b, 30)
    task = previous["task"]
    state = previous["division"][:2]
    if (
        any(v["task"] != task or v["division"][:2] != state for v in [a, b, previous])
        or len({v["division"] for v in (a, b, previous)}) != 3
    ):
        raise ValueError("Use distinct history, adaptation and forecast divisions in one state and one task")
    if a["first_year"] + 30 < previous["first_year"] + 50 or b["first_year"] != a["first_year"] + 10:
        raise ValueError("Adaptation labels must be new and precede the forecast")
    program, trace = adapt(record["policy"], task, labels, tape(state, task, "reset"))
    prediction = Forecast(task, years).predict(program)
    write(
        out,
        {
            "policy_digest": key,
            "adaptation_digest": sha(adaptation),
            "context_digest": sha(context),
            "first_forecast_year": b["first_year"] + 30,
            "task": task,
            "division": b["division"],
            "decision": trace,
            "program": program,
            "forecast": prediction,
        },
    )
    return sha(out)
