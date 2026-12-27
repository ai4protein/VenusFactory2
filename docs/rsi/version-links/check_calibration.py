"""Check the public numerical preflight without live access or private transcripts.

The archive hash binds the observed projection only. No public check of this
file can authenticate the original CLI events or identify an unreported model.
"""
from datetime import datetime, timedelta
from hashlib import sha256
import json
import math
from pathlib import Path
import re

BASE = Path(__file__).resolve().parent
METRICS = ("input_tokens","output_tokens","total_tokens","cached_input_tokens","reasoning_output_tokens")
HEXDIGEST = re.compile("[0-9a-f]{64}")
PROMPT = "d0d4816cb5680b875e45206a3cbd2b8636ad22be141ac86df763f336856c196b"
ARCHIVE = "f689d473c6c0e79f3fd0a7a03b9d9d0ad4eb5eaed81a41c3bd391892e801c1be"
HEADER = {"synthetic", "waves", "requested", "effort", "seconds_limit", "slots", "errors",
          "passed", "totals", "prompt_digest"}
SLOT = {*METRICS, "cost_usd", "actual_model", "version", "error", "events", "reconnections",
        "https_retry", "seconds", "turn_completed_seconds", "completed_by_360s", "answer_sha256",
        "started", "finished", "problems", "exit", "formula_digest", "receipt"}


def require(condition, name):
    if not condition:
        raise ValueError("Preflight verification failed for "+name)


def _time(value):
    require(type(value) is str, "timestamp type")
    stamp = datetime.fromisoformat(value)
    require(stamp.utcoffset() == timedelta() and stamp.isoformat() == value, "UTC")
    return stamp


def _seconds(value):
    try:
        return type(value) in (float, int) and value >= 0 and math.isfinite(value)
    except OverflowError:
        return False


def _counter(value):
    return type(value) is int and 0 <= value < 2**63


def _events(row):
    # This is the archived preflight format, not a decoder for future CLI versions.
    events = row["events"]
    require(type(events) is list and all(
        type(item) is list and len(item) == 2 and type(item[0]) is str and _seconds(item[1])
        for item in events), "event format")
    kinds = [event[0] for event in events]
    retries = row["reconnections"]
    require(_counter(retries) and retries <= len(events) and type(row["https_retry"]) is bool,
            "transport")
    expected = (["thread.started", "turn.started"] + ["reconnect"]*retries
                + ["https_retry"]*row["https_retry"] + ["item.completed.agent_message", "turn.completed"])
    require(kinds == expected, "event order or transport")
    t = row["turn_completed_seconds"]
    seconds = [v for _, v in events]
    # The wall measurement includes a separate CLI version check and cleanup.
    require(_seconds(t) and seconds == sorted(seconds) and t <= 720 and t <= row["seconds"] + 1e-6
            and round(t, 6) == seconds[-1] and type(row["completed_by_360s"]) is bool
            and (t <= 360) == row["completed_by_360s"], "event times")


def verify(report, *, frozen=True):
    """Use frozen=False only to exercise the structural checks on synthetic fixtures."""
    expected = [["single-a"],["parallel-a","parallel-b","parallel-c"],["single-b"]]
    require(type(report) is dict and report.keys() == HEADER and report["prompt_digest"] == PROMPT,
            "public fields or prompt")
    require(report["synthetic"] is True and report["waves"]==expected and
            report["requested"]=="gpt-6.3-astra" and report["effort"]=="ultra" and
            type(report["seconds_limit"]) is int and report["seconds_limit"]==720,"profile")
    rows = report["slots"]
    require(type(rows) is dict and set(rows)==set(sum(expected,[])) and report["errors"] == {}
            and report["passed"] is True, "complete waves")
    previous = None
    receipts = set()
    for wave in expected:
        starts, ends = [], []
        for key in wave:
            r = rows[key]
            require(type(r) is dict and r.keys() == SLOT, "public slot fields")
            s,e = [_time(r[k]) for k in ("started","finished")]
            starts.append(s)
            ends.append(e)
            require(_seconds(r["seconds"]) and e>s and abs((e-s).total_seconds()-r["seconds"])<2,
                    "clock agreement")
            require(all(type(r[k]) is str and HEXDIGEST.fullmatch(r[k])
                        for k in ("answer_sha256","formula_digest","receipt"))
                    and r["receipt"] not in receipts,
                    "commitments")
            receipts.add(r["receipt"])
            require(type(r["exit"]) is int and r["exit"]==0 and r["cost_usd"] is None
                    and r["actual_model"] in (None,report["requested"])
                    and type(r["version"]) is str and re.fullmatch(r"codex-cli [a-zA-Z0-9_.+-]{1,64}", r["version"])
                    and r["problems"] == [] and r["error"] is None,"delivery")
            _events(r)
            i,o,n,c,q=[r[k] for k in METRICS]
            require(all(_counter(y) for y in (i,o,n)) and n==i+o and
                    (c is None or type(c) is int and 0<=c<=i) and
                    (q is None or type(q) is int and 0<=q<=o),"usage")
        require(previous is None or min(starts)>=previous,"wave order")
        require(max(starts)<min(ends),"overlapping calls")
        previous = max(ends)
    require(type(report["totals"]) is dict and set(report["totals"]) == set(METRICS), "total fields")
    for name in METRICS:
        v = [r[name] for r in rows.values() if r[name] is not None]
        entry = report["totals"][name]
        require(type(entry) is dict and all(type(x) is int for x in entry.values())
                and entry == dict(known=sum(v),unknown=5-len(v)),name)
    if frozen:
        raw = (json.dumps(report, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()
        require(sha256(raw).hexdigest() == ARCHIVE, "archive digest")
    return dict(total=report["totals"]["total_tokens"],reported_model=sum(
        r["actual_model"] is not None for r in rows.values()),
        early=sum(r["completed_by_360s"] for r in rows.values()))


def verify_file(path):
    require(path.is_file() and not path.is_symlink(), "public file")
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    require(sha256(raw).hexdigest() == ARCHIVE, "file digest")
    return verify(json.loads(raw))


if __name__=="__main__":
    print(verify_file(BASE/"calibration.json"))
