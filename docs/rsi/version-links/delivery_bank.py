"""One immutable wave of local numerical deliveries.

The caller supplies a trusted, restrictive program parser and checks STOP
against all recorded problems before starting another wave. No private answer,
prompt, exception message or caller-provided prose enters the public rows.
"""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
import json
import math
from pathlib import Path
import re

import delivery
import edits
from calibrate import FIELDS, STOP
from reader import digest, require, wire


TIMEOUT = 720
PUBLIC = (*delivery.COUNTERS, "cost_usd", "actual_model", "version", "error", "events",
          "reconnections", "https_retry", "seconds", "turn_completed_seconds",
          "completed_by_360s", "answer_sha256", "started", "finished", "problems",
          "exit", "prompt_sha256")
EVENTS = frozenset((
    "invalid", "unknown", "reconnect", "https_retry", "thread.started", "turn.started",
    "item.started.reasoning", "item.completed.reasoning", "item.started.agent_message",
    "item.completed.agent_message", "turn.completed", "unexpected_item", "turn.failed",
    "response.failed", "error",
))
PROBLEMS = STOP | {
    "invalid_event", "after_completion", "turn_failed", "invalid_thread", "duplicate_turn",
    "missing_start", "unexpected_message", "invalid_completion", "invalid_usage", "timeout",
    "cli_failed", "missing_completion", "oversize_response", "invalid_response",
    "invalid_cli_version", "pipe_in", "pipe_out", "pipe_err", "pipe_unclosed",
    "transport_exception", "event_limit",
}
PRIORITY = ("model_mismatch", "model_unavailable", "effort_mismatch", "unexpected_tool", "timeout")
SUPERVISOR = frozenset("u d n avg mag under over rate last".split())


def _stamp(value):
    require(type(value) is str, "timestamp")
    stamp = datetime.fromisoformat(value)
    require(stamp.utcoffset() == timedelta() and stamp.isoformat() == value, "UTC timestamp")
    return stamp


def _seconds(value):
    return type(value) in (float, int) and 0 <= value < 2**63 and math.isfinite(value)


def _validate(row):
    problems = row["problems"]
    require(type(problems) is list and all(type(p) is str and p in PROBLEMS for p in problems)
            and len(problems) == len(set(problems)), "problem codes")
    expected = next((p for p in PRIORITY if p in problems), problems[0] if problems else None)
    require(row["error"] == expected, "error code")
    require(row["actual_model"] in (None, delivery.MODEL, "mismatch")
            and (row["actual_model"] == "mismatch") == ("model_mismatch" in problems)
            and row["model_unavailable"] is ("model_unavailable" in problems), "model report")
    usage = {k: row[k] for k in delivery.COUNTERS}
    require(delivery._counts(usage) == usage and row["cost_usd"] is None, "usage")
    version, status = row.get("version"), row.get("exit")
    require(version is None or type(version) is str and
            re.fullmatch(r"codex-cli [a-zA-Z0-9_.+-]{1,64}", version), "CLI version")
    require(status is None or type(status) is int, "exit status")
    elapsed = row["seconds"]
    start, end = _stamp(row["started"]), _stamp(row["finished"])
    require(_seconds(elapsed) and end >= start and
            abs((end - start).total_seconds() - elapsed) < 2, "wall clock")
    events = row["events"]
    require(type(events) is list and len(events) <= 4096, "event count")
    last = 0
    kinds, completions = [], []
    for item in events:
        require(type(item) is list and len(item) == 2 and type(item[0]) is str
                and item[0] in EVENTS and _seconds(item[1])
                and last <= item[1] <= elapsed + 1e-6, "event")
        kind, last = item
        kinds.append(kind)
        if kind == "turn.completed":
            completions.append(last)
    retry, fallback = row["reconnections"], row["https_retry"]
    require(type(retry) is int and retry >= 0 and type(fallback) is bool, "retry counters")
    done = row["turn_completed_seconds"]
    require(done is None or _seconds(done) and done <= elapsed + 1e-6, "completion time")
    require(row["completed_by_360s"] is (done is not None and done <= 360), "completion flag")
    if "event_limit" in problems:
        require(len(events) == 4096 and retry >= kinds.count("reconnect")
                and ("https_retry" not in kinds or fallback), "truncated events")
    else:
        require(retry == kinds.count("reconnect") and fallback == ("https_retry" in kinds),
                "transport counters")
        require((done is None and len(completions) != 1) or
                (done is not None and completions == [round(done, 6)]), "completion event")
    if not problems:
        require(status == 0 and version is not None and done is not None
                and kinds[-1:] == ["turn.completed"] and kinds.count("turn.started") == 1
                and kinds.count("item.completed.agent_message") == 1
                and kinds.index("turn.started") < kinds.index("item.completed.agent_message")
                and not set(kinds) & {"invalid", "unknown", "unexpected_item", "error",
                                      "response.failed", "turn.failed"}, "successful turn")
    if "answer_sha256" in row:
        require(type(row["answer_sha256"]) is str and
                re.fullmatch("[0-9a-f]{64}", row["answer_sha256"]), "answer hash")


def _review(node, variables):
    """Only numeric trees in the two reviewed languages may cross the boundary."""
    if type(node) in (int, float):
        return  # wire() has already rejected non-finite values.
    if type(node) is str:
        require(node in variables, "unreviewed variable")
        return
    require(type(node) is list and node and type(node[0]) is str and
            edits.OPS.get(node[0]) == len(node) - 1, "unreviewed operation")
    for child in node[1:]:
        _review(child, variables)


def _program(tree):
    require(type(tree) is dict, "program tree")
    if set(tree) == {"entry", "keep"}:
        fields = {"entry": SUPERVISOR, "keep": SUPERVISOR}
    else:
        require(set(tree) == {"case", "edit"}, "unreviewed program fields")
        fields = {"case": edits.CASE, "edit": edits.EDIT}
    encoded = wire(tree)
    public = json.loads(encoded)
    for field, variables in fields.items():
        _review(public[field], variables)
    return public, digest(encoded)


def _public(path, slot, prompt, parse):
    require(path.is_file() and not path.is_symlink(), "missing or indirect receipt")
    blob = path.read_bytes()
    row = json.loads(blob, object_pairs_hook=delivery._unique)
    require(type(row) is dict and row["id"] == slot and row["prompt"] == prompt
            and row["prompt_sha256"] == digest(prompt) and row["requested"] == delivery.MODEL
            and row["effort"] == delivery.EFFORT and type(row["timeout_limit"]) is int
            and row["timeout_limit"] == TIMEOUT, "changed prompt or profile")
    _validate(row)
    out = {k: row.get(k) for k in PUBLIC}
    out.update(receipt=digest(blob), program=None)
    raw = row["raw"]
    if row["error"] is not None:
        require(raw is None, "unexpected answer on failure")
        return out
    require(type(raw) is str and len(raw) == row["response_characters"] <= delivery.LIMIT
            and digest(raw) == row["answer_sha256"], "changed answer")
    answer = json.loads(raw, object_pairs_hook=delivery._unique)
    require(type(answer) is dict and set(answer) == set(FIELDS) and
            all(type(v) is str and v.strip() for v in answer.values()), "answer schema")
    try:
        program, fingerprint = _program(parse(answer["program"]))
    except (ValueError, TypeError, RecursionError):
        out["error"] = "invalid_program"
    else:
        out.update(program=program, formula_digest=fingerprint)
    return out


def _check_paths(paths):
    for path in paths.values():
        pending = path.with_suffix(".pending")
        require(not pending.exists() and not pending.is_symlink() and not path.is_symlink()
                and (not path.exists() or path.is_file()), "interrupted or indirect slot")


def run(folder: Path, prompts: dict[str, str], live: bool, parse: Callable[[str], dict]) -> dict[str, dict]:
    """Reserve one fresh wave or verify a fully recorded wave. Never fill holes."""
    require(type(live) is bool and callable(parse) and type(prompts) is dict
            and 1 <= len(prompts) <= 3, "wave configuration")
    prompts = prompts.copy()
    folder = Path(folder)
    for key, prompt in prompts.items():
        require(type(key) is str and re.fullmatch("[a-z0-9][a-z0-9-]{0,59}", key)
                and not re.fullmatch("con|prn|aux|nul|com[0-9]|lpt[0-9]", key)
                and type(prompt) is str and prompt.strip(), "slot configuration")
        prompt.encode("utf8")
    if live:
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    require(folder.is_dir() and not folder.is_symlink(), "missing or indirect wave directory")
    paths = {k: folder / (k + ".json") for k in prompts}
    _check_paths(paths)
    existing = sum(p.exists() for p in paths.values())
    if existing != len(paths):
        require(live and not existing, "incomplete wave")
        with ThreadPoolExecutor(max_workers=len(paths)) as pool:
            jobs = [pool.submit(delivery.invoke, path, k, prompts[k], FIELDS, timeout=TIMEOUT)
                    for k, path in paths.items()]
            for job in jobs:
                job.result()
        _check_paths(paths)
    return {k: _public(path, k, prompts[k], parse) for k, path in paths.items()}
