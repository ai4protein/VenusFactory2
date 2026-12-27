"""Offline audit of the public historical-loop schedule and delivery projection.

This checks reported events, not the original CLI stream. Missing model names,
unknown events and truncated streams are reported separately. No hidden response,
provider identity, tool isolation or unreported usage can be authenticated here.
"""
from collections import Counter
from datetime import datetime, timedelta
from fractions import Fraction
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parent
LOCK = "c7f78d118246b5335a7a6b6cc638f52d72819c5ecea0388e95415eee9a6a9344"
ARMS = ("linked", "masked", "reassigned")
METRICS = ("input_tokens", "output_tokens", "total_tokens", "cached_input_tokens",
           "reasoning_output_tokens")
SLOT = {*METRICS, "actual_model", "version", "started", "finished", "events", "seconds",
        "turn_completed_seconds", "completed_by_360s", "exit", "reconnections", "https_retry",
        "prompt_sha256", "answer_sha256", "receipt", "program", "cost_usd", "error", "problems"}
PRIORITY = ("model_mismatch", "model_unavailable", "effort_mismatch", "unexpected_tool", "timeout")
HALT = {*PRIORITY[:4], "desktop_unavailable"}
SETUP = {"desktop_unavailable", "invalid_cli_version", "transport_exception"}
PROBLEMS = {*PRIORITY, *SETUP, "invalid_event", "after_completion", "turn_failed", "invalid_thread",
            "duplicate_turn", "missing_start", "unexpected_message", "invalid_completion",
            "invalid_usage", "cli_failed", "missing_completion", "oversize_response",
            "invalid_response", "pipe_in", "pipe_out", "pipe_err", "pipe_unclosed", "event_limit"}
EVENTS = {"thread.started", "turn.started", "turn.completed", "reconnect", "https_retry",
          "item.started.agent_message", "item.completed.agent_message", "item.started.reasoning",
          "item.completed.reasoning", "turn.failed", "response.failed", "error",
          "unexpected_item", "invalid", "unknown"}


def _require(condition, label):
    if not condition:
        raise ValueError("Public slot audit failed at " + label)


def _wire(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()


def _fields(obj, keys):
    _require(type(obj) is dict and obj.keys() == keys, "public field boundary")


def _digest(text):
    return type(text) is str and re.fullmatch("[0-9a-f]{64}", text) is not None


def _counter(x):
    return type(x) is int and 0 <= x < 2**63


def _seconds(x):
    return type(x) in (int, float) and 0 <= x < 2**63 and isfinite(x)


def _stamp(text):
    stamp = datetime.fromisoformat(text)
    _require(stamp.utcoffset() == timedelta() and stamp.isoformat() == text, "UTC timestamp")
    return stamp


def _slot(g, p, arm):
    return f"g{g}-s{p}-" + ("common" if g == 1 else arm)


def _lock(meta, commitment):
    # Authenticate the exact file roster before using any path from the lock.
    _require(commitment == LOCK == sha256(_wire(meta)).hexdigest(), "published lock")
    waves = [[_slot(1, p, "") for p in range(3)]]
    for g in range(2, 6):
        for shift in range(g, g+3):
            waves.append([_slot(g, p, ARMS[(shift+p) % 3]) for p in range(3)])
    _require(meta["waves"] == waves and meta["model"] == "gpt-6.3-astra"
             and meta["effort"] == "ultra" and meta["timeout"] == 720
             and meta["characters"] == 8000, "schedule or profile")
    files = dict(meta["files"])
    files["../version-links/transfer_offers.json"] = meta["offers"]
    for name, expected in files.items():
        path = ROOT/name
        _require(path.is_file() and not path.is_symlink()
                 and sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest() == expected,
                 "source or offers changed")
    return waves


def _program(tree):
    _fields(tree, {"entry", "keep"})
    arities = {"add": 2, "sub": 2, "mul": 2, "div": 2, "min": 2, "max": 2, "abs": 1, "ifpos": 3}
    for root in tree.values():
        stack, count = [(root, 1)], 0
        while stack:
            node, depth = stack.pop()
            count += 1
            _require(depth <= 8 and count <= 48, "tree bounds")
            if type(node) is list:
                _require(node and type(node[0]) is str and arities.get(node[0]) == len(node)-1,
                         "unreviewed operator")
                stack.extend((v, depth+1) for v in node[1:])
            elif type(node) is str:
                _require(node in {"u", "d", "n", "avg", "mag", "under", "over", "rate", "last"},
                         "unreviewed variable")
            else:
                _require(type(node) in (int, float) and -8 <= node <= 8
                         and 1_000_000 % Fraction(str(node)).denominator == 0, "tree constant")


def _usage(r):
    i, o, n, cached, reasoning = values = [r[k] for k in METRICS]
    _require(all(v is None or _counter(v) for v in values) and r["cost_usd"] is None, "usage")
    if i is not None and o is not None:
        _require(n == i+o, "total tokens")
    for child, parent in ((cached, i), (reasoning, o), (i, n), (o, n)):
        _require(child is None or parent is None or child <= parent, "usage subset")
    if r["turn_completed_seconds"] is None or "invalid_usage" in r["problems"]:
        _require(all(v is None for v in values), "usage without a unique valid completion")


def _events(r, problems):
    events = r["events"]
    _require(type(events) is list and len(events) <= 4096, "event roster")
    last, kinds, completed = 0, [], []
    for item in events:
        _require(type(item) is list and len(item) == 2 and item[0] in EVENTS and _seconds(item[1])
                 and last <= item[1] <= r["seconds"]+1e-6, "event format, order or timing")
        kind, last = item
        if completed and kind != "invalid":
            _require("after_completion" in problems, "event after completion")
        if kind == "turn.completed":
            completed.append(last)
        kinds.append(kind)
    counts = Counter(kinds)
    truncated = "event_limit" in problems
    _require(not truncated or len(events) == 4096, "event limit")
    retry, fallback = r["reconnections"], r["https_retry"]
    _require(_counter(retry) and type(fallback) is bool and retry >= counts["reconnect"]
             and (fallback or "https_retry" not in counts), "transport warnings")
    done = r["turn_completed_seconds"]
    _require(done is None or _seconds(done) and done <= r["seconds"]+1e-6, "completion time")
    _require(r["completed_by_360s"] is (done is not None and done <= 360), "360 second flag")
    if not truncated:
        _require(retry == counts["reconnect"] and fallback == ("https_retry" in counts),
                 "transport counts")
        _require((done is None and len(completed) != 1)
                 or (done is not None and completed == [round(done, 6)]), "completion event")
    if problems & SETUP:
        _require(len(problems) == 1, "launch failure")
        _require(not counts.keys() & {"unexpected_item", "invalid", "unknown"},
                 "tool or unknown event hidden by setup failure")
        if "transport_exception" not in problems:
            _require(not events and r["version"] is None and r["exit"] is None
                     and r["answer_sha256"] is None, "unexpected setup evidence")
        return counts
    _require(r["version"] is not None, "CLI not recorded")
    if "timeout" in problems:
        _require(r["exit"] is None and r["seconds"] >= 720-1e-6, "timeout")
    else:
        _require(type(r["exit"]) is int and (r["exit"] != 0) == ("cli_failed" in problems),
                 "CLI exit")
    for code, present in (("invalid_event", bool(counts["unknown"]+counts["invalid"])),
                          ("unexpected_tool", "unexpected_item" in counts),
                          ("turn_failed", bool(counts.keys() & {"error", "turn.failed", "response.failed"})),
                          ("duplicate_turn", counts["turn.started"] > 1)):
        _require((not present or code in problems) and (truncated or present == (code in problems)),
                 "event and failure mismatch")
    if not truncated:
        _require(("missing_completion" in problems) == (not completed), "missing completion")
        _require(len(completed) < 2 or "invalid_completion" in problems, "duplicate completion")
        if "item.completed.agent_message" not in counts:
            _require(r["answer_sha256"] is None, "orphan response digest")
    if not problems:
        _require(done is not None and done <= 720 and r["answer_sha256"] is not None
                 and counts["turn.started"] == counts["item.completed.agent_message"] == 1
                 and counts["thread.started"] <= 1 and kinds[-1] == "turn.completed",
                 "successful completion")
        start = kinds.index("turn.started")
        _require(all(not k.startswith("item.") for k in kinds[:start])
                 and "thread.started" not in kinds[start:], "turn boundaries")
    return counts


def _delivery(r, receipts):
    _require(type(r) is dict, "slot")
    ok = r["error"] is None
    _fields(r, SLOT | ({"formula_digest"} if ok else set()))
    marks = r["problems"]
    _require(type(marks) is list and len(marks) == len(set(marks))
             and set(marks) <= PROBLEMS, "problem codes")
    issues = set(marks)
    expected = next((v for v in PRIORITY if v in issues), marks[0] if marks else None)
    _require(r["error"] == expected or (not marks and r["error"] == "invalid_program"),
             "failure priority")
    _require(r["actual_model"] in (None, "gpt-6.3-astra", "mismatch")
             and (r["actual_model"] == "mismatch") == ("model_mismatch" in issues), "model report")
    _require(_digest(r["prompt_sha256"]) and _digest(r["receipt"]) and r["receipt"] not in receipts
             and (r["answer_sha256"] is None or _digest(r["answer_sha256"])), "commitments")
    receipts.add(r["receipt"])
    _require(r["version"] is None or re.fullmatch(r"codex-cli [a-zA-Z0-9_.+-]{1,64}", r["version"]),
             "CLI version")
    start, end = _stamp(r["started"]), _stamp(r["finished"])
    _require(_seconds(r["seconds"]) and start <= end
             and abs((end-start).total_seconds()-r["seconds"]) < 2, "clock agreement")
    events = _events(r, issues)
    _usage(r)
    if ok:
        _program(r["program"])
        _require(r["formula_digest"] == sha256(_wire(r["program"])).hexdigest(), "formula digest")
    else:
        _require(r["program"] is None, "failed program exposed")
    return start, end, events


def _ratio(value):
    return type(value) is str and 0 < len(value) < 512 and str(Fraction(value)) == value


def _account(row):
    _fields(row, {"gain", "ceiling", "regret", "actions", "forced", "missed", "harmful_trial",
                  "premature", "harmful_keep"})
    _require(_ratio(row["gain"]) and _ratio(row["ceiling"]) and type(row["regret"]) is list
             and len(row["regret"]) == 4 and all(map(_ratio, row["regret"]))
             and re.fullmatch("[ARW]{20}", row["actions"]) and re.fullmatch("[01]{20}", row["forced"])
             and all(_counter(row[k]) and row[k] <= 20 for k in
                     ("missed", "harmful_trial", "premature", "harmful_keep")), "account projection")


def _paths(report, rounds):
    """Restrict the scientific export to typed data. Numerical replay is separate."""
    stopped = report["stopped"]
    paths = report["partial" if stopped else "paths"]
    _fields(paths, {f"{p}-{arm}" for p in range(3) for arm in ARMS})
    for name, path in paths.items():
        p, arm = name.split("-")
        if not stopped:
            _fields(path, {"path", "readout", "reports"})
            _require(type(path["readout"]) is list and len(path["readout"]) == 6
                     and type(path["reports"]) is list
                     and len(path["reports"]) == (1 if arm == "masked" else 5), "checkpoints")
            for mark in path["readout"]:
                _fields(mark, {"value", "audit"})
                _require(_ratio(mark["value"]), "readout")
                _account(mark["audit"])
            for table in path["reports"]:
                _require(type(table) is list and len(table) == 4 and all(
                    type(row) is list and len(row) == 10 and
                    all(type(x) in (float, int) and isfinite(x) for x in row) for row in table),
                    "writer report projection")
            path = path["path"]
        _require(type(path) is list and len(path) == rounds, "completed rounds")
        for g, row in enumerate(path, 1):
            reassigned = arm == "reassigned" and g < 5
            keys = {"slot", "incumbent", "base", "before", "after", "offers", "decisions",
                    "action", "installed", "realized"}
            _fields(row, keys | ({"mapping"} if reassigned else set()))
            _program(row["incumbent"])
            _program(row["installed"])
            _account(row["before"])
            _require(row["slot"] == _slot(g, p, arm) and _ratio(row["base"])
                     and _ratio(row["realized"]), "scheduled row")
            if reassigned:
                m = row["mapping"]
                _fields(m, {"crossing", "changed", "different_report"})
                _require(type(m["different_report"]) is bool and all(
                    _counter(m[k]) and m[k] <= 20 for k in ("crossing", "changed")), "mapping")
            if report["slots"][row["slot"]]["error"] is not None:
                _require(row["action"] == "F" and row["after"] is None and row["offers"] is None
                         and row["decisions"] == {}, "failed slot disposition")
                continue
            _account(row["after"])
            _require(row["action"] in ("A", "W", "R") and type(row["offers"]) is list
                     and len(row["offers"]) == 4 and all(map(_ratio, row["offers"])), "proposal")
            _fields(row["decisions"], {"self", "initial", "fixed", "refuse", "accept", "withdraw"})
            for d in row["decisions"].values():
                _require(type(d) is list and len(d) == 5 and all(type(v) is bool for v in d[:3])
                         and all(map(_ratio, d[3:])), "decision projection")


def _audit(report, meta):
    stopped = report["stopped"]
    _require(type(stopped) is bool, "stop flag")
    _fields(report, {"slots", "stopped", "lock", "budget", "partial" if stopped else "paths"})
    waves = _lock(meta, report["lock"])
    slots = report["slots"]
    _require(type(slots) is dict and 0 < len(slots) <= 39 and len(slots) % 3 == 0, "wave size")
    n = len(slots)//3
    _fields(slots, {s for wave in waves[:n] for s in wave})
    receipts, events, previous = set(), Counter(), None
    for i, wave in enumerate(waves[:n], 1):
        rows = [slots[k] for k in wave]
        times = [_delivery(row, receipts) for row in rows]
        _require(previous is None or previous <= min(start for start, _, _ in times), "wave order")
        previous = max(end for _, end, _ in times)
        dispatched = [(start, end) for start, end, tags in times if tags]
        if len(dispatched) > 1:
            _require(max(x for x, _ in dispatched) < min(y for _, y in dispatched), "concurrency")
        for _, _, tags in times:
            events.update(tags)
        halt = any(HALT.intersection(r["problems"]) for r in rows) or all(r["error"] for r in rows)
        _require(bool(halt) == (stopped and i == n), "stop boundary")
    _require(stopped or n == 13, "missing wave")
    rows = list(slots.values())
    counters = {}
    for k in METRICS:
        values = [r[k] for r in rows if r[k] is not None]
        counters[k] = dict(known=sum(values), unknown=len(rows)-len(values))
    budget = dict(calls=len(rows), counters=counters, reconnects=sum(r["reconnections"] for r in rows),
                  failures=dict(Counter(r["error"] for r in rows if r["error"])),
                  https=sum(r["https_retry"] for r in rows))
    _require(_wire(budget) == _wire(report["budget"]), "usage and failures")
    _paths(report, int(waves[n-1][0][1])-1 if stopped else 5)
    return dict(**budget, waves=n, stopped=stopped, early=sum(r["completed_by_360s"] for r in rows),
                missing_model=sum(r["actual_model"] is None for r in rows),
                unknown_events=events["unknown"]+events["invalid"], unexpected_items=events["unexpected_item"],
                truncated=sum("event_limit" in r["problems"] for r in rows))


def verify(report, meta):
    """Audit a full report or an early stop ending on a complete delivery wave."""
    try:
        return _audit(report, meta)
    except (TypeError, KeyError, IndexError, OverflowError, ZeroDivisionError, RecursionError) as exc:
        raise ValueError("Malformed public slot data") from exc
