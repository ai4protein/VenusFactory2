"""Common checks and names for the offline assessment change study."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
SOURCE = HERE / "source"
ROOT = HERE.parents[2]
OLDER = HERE.parent / "evidence-availability"
RUNTIME = ROOT / "src" / "agent" / "scientist" / "evidence_lab"
UPSTREAM = {
    "docs/rsi/evidence-availability/access_records.py": "f485e7d122b1446fe3e8d4cba99dfd376300e3570f847b32b61a297c0e914dbf",
    "docs/rsi/evidence-availability/verify_journals.py": "c0be45cbe6f7a776b205f5b0414db5d433264a548cba99142e95621ea0acd0ff",
    "docs/rsi/evidence-availability/availability.py": "7e176e0cbcae51082b751347e8b3b46b79056b76c7f41b4a2a3caae4ed32eaf3",
    "docs/rsi/evidence-availability/access_forecast.py": "3ea248c5683875c028f6363f28c033ed52527af39e2066861b90446185dfc339",
    "docs/rsi/evidence-availability/access_oracle.py": "67dba54a160c51f98aeab1c84a667ced81ca091a6b5ba442f321e2b1cdd3c4d6",
    "docs/rsi/evidence-availability/verify_forecasts.py": "5b620a60d7baca2ed0b7e5d212ef32d2d92146f5f4fff5e2c2cde93e845bff4f",
    "src/agent/scientist/evidence_lab/audit_policy.py": "dc0f9c2dcde1aacf4171de9d0d3cdabe9895618b0af43d000e6fa6050f4a2561",
    "src/agent/scientist/evidence_lab/forecast_trajectory.py": "2fb1126fac56c6a35d94835bad49ffd36a0adcab77515ed30439efb19bdb98a2",
    "src/agent/scientist/evidence_lab/forecast_review.py": "997d7851124b8c531c8dc3e31cfabe45c47070caddb8872c8fe1c06702511bb7"
}
WAVES = ("wave1", "wave2", "wave3", "wave4")
QUEUE = ("fit", "library", *WAVES)
SIZES = (82, 38, 40, 41, 40, 39)


def need(ok, message="invalid assessment record"):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def pack(item):
    return (json.dumps(item, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                       allow_nan=False) + "\n").encode("ascii")


def key(*items):
    return sha(pack(["edition33", *items]).rstrip(b"\n"))


def read(path, expected=None):
    need(path.is_absolute() and path.resolve() == path and path.is_file())
    data = path.read_bytes()
    need(expected is None or expected == sha(data), "different input")
    return data


def document(path, expected=None):
    data = read(path, expected)
    result = json.loads(data)
    need(pack(result) == data, "unexpected JSON representation")
    return result


def put(file, payload):
    need(file.is_absolute() and not file.is_symlink() and file.parent.resolve() == file.parent)
    need(type(payload) is bytes and payload)
    with file.open("xb") as stream:
        need(stream.write(payload) == len(payload))
        stream.flush()
        os.fsync(stream.fileno())
    need(read(file) == payload)
    return sha(payload)


def private(variable="VF2_REVIEW_CACHE"):
    name = Path(os.environ[variable])
    need(name.is_absolute() and name.resolve() == name and name.is_dir())
    need(not name.is_relative_to(ROOT) and not ROOT.is_relative_to(name))
    return name


def verify_dependencies():
    for relative, digest in UPSTREAM.items():
        read(ROOT / relative, digest)


def offline(event, args):
    if event.startswith("socket.") or event == "urllib.Request":
        raise PermissionError("network unavailable in assessment calculation")


def ledger(files):
    paths = sorted(files)
    need(paths and len(paths) == len(set(paths)))
    return {f.relative_to(ROOT).as_posix(): sha(read(f)) for f in paths}


def sources():
    names = (
        "date_capacity.py", "support_days.py", "test_dates.py", "count_pairs.py",
        "paired_fields.py", "second_fields.py", "file_index.py", "safe_jats.py",
        "test_eligibility.py", "pairs.json", "overlap.json", "timing.json", "capacity.json",
    )
    return tuple(SOURCE / k for k in names)


def integer(x, lo, hi):
    return type(x) is int and lo <= x <= hi


def averaged(a, n):
    need(type(a) is int and type(n) is int and n > 0)
    value = (abs(a)*2 + n) // (2*n)
    return -value if a < 0 else value


def clamp(a):
    return max(-1000, min(1000, a))


def labelled(rows, count):
    need(type(rows) is list and len(rows) == count)
    return rows


for folder in (ROOT / "src", SOURCE, OLDER):
    if str(folder) not in sys.path:
        sys.path.append(str(folder))
