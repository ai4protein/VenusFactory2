"""Public readback for all assigned slots, using only the Python standard library."""
from collections import Counter, defaultdict
from datetime import datetime
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent
PLAN = "fb7cbbc2c823bc6cb8ac689297cdf68880e627b7560ec4c9f5f6f8def4dfabb0"
FIRST = "55b6aec38dabca2666f42f61524dad28617895e127cd6852f01ce8e702f49744"
ARMS = ("matched", "displaced", "withheld")
FIELDS = ("rank", "install", "restore", "update", "select", "probe")
TOKENS = ("input_tokens", "output_tokens", "total_tokens", "cached_input_tokens", "reasoning_output_tokens")
COMPONENTS = ("seconds", "reconnects", "cost_usd")
COLUMNS = set(("case request receipt status rule issues version requested effort confirmed_model "
               "confirmed_effort seconds usage source cost_usd reconnects input_bytes response_chars "
               "pending exit_code interruption").split())


def check(ok, label="public ledger mismatch"):
    if not ok:
        raise ValueError(label)


def digest(data):
    return sha256(data).hexdigest()


def encode(value):
    return (json.dumps(value, ensure_ascii=True, separators=(",", ":"), sort_keys=True, allow_nan=False) + "\n").encode()


def valid(value):
    return type(value) is str and bool(re.fullmatch("[a-f0-9]{64}", value))


def contents(path, expected):
    check(path.resolve() == path and path.is_file() and valid(expected))
    data = path.read_bytes()
    check(digest(data) == expected, "wrong digest for " + path.name)
    return data


def artifact(name, key):
    raw = contents(ROOT / name, key)
    if name.endswith(".jsonl"):
        data = list(map(json.loads, raw.splitlines()))
        check(b"".join(map(encode, data)) == raw)
    else:
        data = json.loads(raw)
        check(encode(data) == raw)
    return data


def sources(records):
    base = ROOT.parents[2]
    for path, sha in records.items():
        name = base / path
        check(name.is_relative_to(base) and ".." not in name.parts)
        contents(name, sha)


def name(block, arm, g):
    return f"index25-{block:02}-{arm}-{g}"


def order():
    batches = [[name(b, "shared", 1) for b in range(first, first + 3)] for first in (0, 3, 6, 9)]
    for g, first in enumerate((0, 5, 10, 3), 2):
        for b in [*range(first, 12), *range(first)]:
            s = (b + g) % 3
            batches.append([name(b, arm, g) for arm in (ARMS + ARMS)[s:s + 3]])
    return batches


def assignment(record, runtime):
    check(set(record) == COLUMNS)
    check(record["requested"] == runtime["requested"] and record["effort"] == runtime["effort"])
    check(type(record["confirmed_model"]) is type(record["confirmed_effort"]) is bool)
    check(record["version"] in (None, runtime["cli"]))
    status = record["status"]
    check(status in ("failed_delivery", "valid", "invalid_expression"))
    check(record["issues"] == sorted(set(record["issues"])))
    check(all(re.fullmatch("[a-z_]{1,60}", word) for word in record["issues"]))
    check((status == "failed_delivery") == bool(record["issues"]))
    check(0 < record["input_bytes"] <= 24000 and valid(record["request"]))
    if status != "failed_delivery":
        check(0 < record["response_chars"] <= 8000 and record["exit_code"] == 0 and record["version"])
    if status == "valid":
        check(set(record["rule"]) == set(FIELDS))
        for line in record["rule"].values():
            check(type(line) is str and re.fullmatch(r"-?\d{1,3}[a-z]{0,2}( -?\d{1,3}[a-z]{0,2}){0,15}", line))
    else:
        check(record["rule"] is None)
    for key in ("receipt", "interruption", "pending"):
        check(record[key] is None or valid(record[key]))
    check((record["receipt"] is None) != (record["interruption"] is None))
    if record["receipt"] is None:
        check(record["issues"] == ["interrupted_reservation"] and record["exit_code"] is None)
    values = record["usage"]
    check(set(values) == set(TOKENS))
    check(all(v is None or (type(v) is int and v >= 0) for v in values.values()))
    left, right, total, reused, reasoning = (values[k] for k in TOKENS)
    check(record["source"] in ("reported", "summed", "unknown"))
    check((total is None) == (record["source"] == "unknown"))
    if record["source"] == "summed":
        check(None not in (left, right))
    if None not in (left, right):
        check(total == left + right)
    for part, whole in ((left, total), (right, total), (reasoning, right), (reused, left)):
        check(part is None or whole is None or part <= whole)


def totals(rows, actual):
    check(len(rows) == actual["n"])
    for label, column in (("versions", "version"), ("exits", "exit_code"),
                          ("sources", "source"), ("response_status", "status")):
        values = [str(r[column]) if r[column] is not None or label != "versions" else "missing" for r in rows]
        check(dict(Counter(values)) == actual[label])
    check(dict(Counter(v for r in rows for v in r["issues"])) == actual["errors"])
    for key in ("confirmed_model", "confirmed_effort"):
        check(sum(r[key] for r in rows) == actual[key])
    for k in TOKENS + COMPONENTS:
        values = [r["usage"][k] if k in TOKENS else r[k] for r in rows]
        measured = [v for v in values if v is not None]
        check(all(type(v) in (int, float) and v >= 0 and math.isfinite(v) for v in measured))
        count = len(rows) - len(measured)
        total = None
        if measured:
            total = round(math.fsum(measured), 8) if k in ("seconds", "cost_usd") else sum(measured)
        check(actual["measured"][k] == total and actual["missing"][k] == count)
        check(actual["totals"][k] == (None if count else total))


def combine(rows, events, programs, usage, runtime, key):
    check(len(rows) == 156 and len(events) == 104)
    check(len({r["receipt"] or r["interruption"] for r in rows}) == len(rows))
    check((usage["requested"], usage["effort"]) == (runtime["requested"], runtime["effort"]))
    grouped = defaultdict(list)
    mapping = {}
    previous = None
    for j, expected in enumerate(order()):
        start, end = events[j * 2:j * 2 + 2]
        records = rows[j * 3:j * 3 + 3]
        check(start["event"] == "reserved" and end["event"] == "terminal")
        check(start["index"] == end["index"] == j and start["plan"] == end["plan"] == key)
        check(start["executable"] == end["executable"] == runtime["executable"])
        a, b = [datetime.fromisoformat(v["utc"]) for v in (start, end)]
        check(a.utcoffset().total_seconds() == b.utcoffset().total_seconds() == 0)
        check((previous is None or previous <= a) and a <= b)
        previous = b
        check(start["cases"] == [[r["case"], r["request"]] for r in records])
        check(end["responses"] == [digest(encode(r)) for r in records])
        check(expected == [r["case"] for r in records])
        begun = end["started"]
        if begun is not None:
            check(begun == sorted(set(begun)) and set(begun) <= set(expected))
        for r in records:
            assignment(r, runtime)
            check(begun is None or r["case"] in begun or r["status"] == "failed_delivery")
            _, block, arm, g = r["case"].split("-")
            mapping[int(block), arm, int(g)] = r["rule"]
            grouped["arms", arm].append(r)
            grouped["revisions", g].append(r)
            if g != "1":
                grouped["cells", arm + "_G" + g].append(r)
    check(len(mapping) == 156 and len(grouped) == 21)
    totals(rows, usage["aggregate"])
    for label in ("arms", "revisions", "cells"):
        check(set(usage[label]) == {k for group, k in grouped if group == label})
        for column in usage[label]:
            totals(grouped[label, column], usage[label][column])
    series = programs["series"]
    check(len(series) == 36)
    check({(v["block"], v["arm"]) for v in series} == {(b, a) for a in ARMS for b in range(12)})
    for v in series:
        check(v["offers"] == [mapping[v["block"], "shared" if g == 1 else v["arm"], g] for g in range(1, 6)])
    summaries = programs["summary_hashes"]
    check(set(summaries) == {r["case"] for r in rows})
    for k, value in summaries.items():
        _, _, arm, g = k.split("-")
        expected = set(ARMS) if g == "1" else set() if g == "5" else {arm}
        check(set(value) == expected and all(valid(x) for x in value.values()))


def run(args):
    check(len(args) == 1 and valid(args[0]))
    archive = artifact("authoring.lock", args[0])
    check(archive["plan"] == PLAN)
    trial = artifact("writers.lock", PLAN)
    first = artifact("first_batch.lock", FIRST)
    check(first["plan"] == PLAN and trial["records"] == order() and len(trial["files"]) == 95)
    sources(trial["files"])
    sources(first["files"])
    version = artifact("runtime.json", trial["runtime"])
    check(first["binary"] == version["executable"])
    names = ("slots.jsonl", "events.jsonl", "programs.json", "usage.json")
    check(set(archive["records"]) == set(names))
    rows, events, series, usage = [artifact(k, archive["records"][k]) for k in names]
    check(first["three_projections"] == digest(encode(rows[:3])))
    check(first["ledger"] == digest(b"".join(map(encode, events[:2]))))
    check(rows[0]["rule"] is None and rows[0]["case"] == first["excluded_offer"])
    totals(rows[:3], first["budget"])
    check(series["fit_hash"] == trial["fit"] and series["control_hashes"] == trial["controls"])
    combine(rows, events, series, usage, version, PLAN)
    print("52 batches, 156 assigned slots, 36 histories", usage["aggregate"]["response_status"],
          usage["aggregate"]["measured"])


if __name__ == "__main__":
    run(sys.argv[1:])
