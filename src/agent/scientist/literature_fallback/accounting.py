"""Per-attempt accounting for the offline literature-screening experiment."""

import csv
import json
import math
from pathlib import Path

COUNTERS = (
    "input_tokens",
    "cached_input_tokens",
    "output_tokens",
    "reasoning_output_tokens",
    "total_tokens",
    "cost_usd",
)
COLUMNS = (
    "route",
    "stage",
    "requested",
    "actual_model",
    "version",
    "started_utc",
    "finished_utc",
    "seconds",
    "http",
    "exit",
    "status",
    "error",
    "finish_reason",
    *COUNTERS,
    "prompt_sha256",
    "answer_sha256",
)


def save(path: Path, obj):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(obj, stream, sort_keys=True, ensure_ascii=False, allow_nan=False, indent=2)
        stream.write("\n")


def _count(value):
    return value if type(value) is int and 0 <= value < 2**63 else None


def _detail(data, key, name):
    field = data.get(key)
    return field.get(name) if isinstance(field, dict) else None


def usage(data):
    """A provider snapshot. Cache and reasoning breakdowns are already included."""
    data = data if isinstance(data, dict) else {}
    prompt = _count(data.get("input_tokens", data.get("prompt_tokens")))
    answer = _count(data.get("output_tokens", data.get("completion_tokens")))
    total = _count(data.get("total_tokens"))
    if total is None and prompt is not None and answer is not None:
        total = prompt + answer
    cached = _detail(data, "prompt_tokens_details", "cached_tokens")
    reasoning = _detail(data, "completion_tokens_details", "reasoning_tokens")
    cost = data.get("cost_usd", data.get("cost"))
    return {
        "input_tokens": prompt,
        "output_tokens": answer,
        "cached_input_tokens": _count(data.get("cached_input_tokens", cached)),
        "reasoning_output_tokens": _count(data.get("reasoning_output_tokens", reasoning)),
        "total_tokens": total,
        "cost_usd": cost if type(cost) in (int, float) and 0 <= cost < math.inf else None,
    }


def summarize(rows):
    result = {
        "attempts": len(rows),
        "successful": sum(r["status"] == "ok" for r in rows),
        "seconds": round(sum(r["seconds"] for r in rows), 3),
    }
    for name in COUNTERS:
        values = [r[name] for r in rows if r.get(name) is not None]
        result[name] = {"reported_sum": sum(values) if values else None, "unknown": len(rows) - len(values)}
    return result


def report(folder, rows, selected):
    with (folder / "tokens.csv").open("x", encoding="utf-8", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    groups = {"all": summarize(rows)}
    for route in {r["route"] for r in rows}:
        groups[route] = summarize([r for r in rows if r["route"] == route])
    save(folder / "usage.json", groups)
    status = {"proposal_from": selected, "deployed": False, **groups["all"]}
    save(folder / "status.json", status)
    return status
