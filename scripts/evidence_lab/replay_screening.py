"""Offline, no-inference audit of the complete screening evidence release."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "docs/rsi/screening-study"
CHECKS = (
    "check_screen_corpus", "score_screening", "check_screening_results", "screen_diagnostic",
    "screen_sensitivity", "check_active_reference", "check_directed", "score_governance", "check_governance",
    "screen_threshold", "screen_calibrate", "check_calibration", "screen_support",
    "run_attribution", "check_attribution", "attribute_upgrades", "stress_attribution",
)


def require_file(path, root):
    resolved = path.resolve(strict=True)
    if not path.is_file() or resolved != path.absolute() or not resolved.is_relative_to(root.resolve()):
        raise ValueError("Expected a plain evidence file inside the checkout")
    return path


def preflight(base=BASE):
    for study, count in ((base, 60), (base / "governance", 42)):
        lock = json.loads(require_file(study / "locked.json", base).read_bytes())
        records = lock["calls"]
        entries = list((study / "calls").iterdir())
        if len(records) != count or {s + ".json" for s in records} != {p.name for p in entries}:
            raise ValueError("Unexpected or pending call")
        for path in entries:
            if sha256(require_file(path, base).read_bytes()).hexdigest() != records[path.stem]:
                raise ValueError("Receipt mismatch " + path.stem)
        key = "dispatch" if study == base else "plan"
        if sha256(require_file(study / "dispatch.json", base).read_bytes()).hexdigest() != lock[key]:
            raise ValueError("Changed protocol manifest")
    for name in ("results.json", "active_results.json", "sensitivity.json", "diagnostic.json",
                 "external/cohorts.json", "external/directed.json", "governance/results.json",
                 "governance/threshold.json"):
        require_file(base / name, base)


def preflight_attribution(base=BASE.parent / "attribution-study"):
    """Reject incomplete, redirected or inconsistent ledgers before any analyses."""
    lock = json.loads(require_file(base / "locked.json", base).read_bytes())
    calls = base / "calls"
    if calls.is_symlink() or calls.resolve(strict=True) != calls.absolute():
        raise ValueError("Unexpected call directory")
    records = lock["receipts"]
    if len(records) != 60 or {p.name for p in calls.iterdir()} != {k+".json" for k in records}:
        raise ValueError("Unexpected or pending attempt")
    for p in calls.iterdir():
        raw = require_file(p, base).read_bytes().replace(b"\r\n", b"\n")
        if sha256(raw).hexdigest() != records[p.stem]:
            raise ValueError("Changed receipt "+p.stem)
    raw = require_file(base / "dispatch.json", base).read_bytes().replace(b"\r\n", b"\n")
    if sha256(raw).hexdigest() != lock["dispatch"]:
        raise ValueError("Changed dispatch")
    for name in ("cohort", "purged", "decisions", "results", "upgrades", "sensitivity"):
        require_file(base / (name+".json"), base)


def verify(name):
    if name not in CHECKS:
        raise ValueError("Unknown check")
    proc = subprocess.run([sys.executable, "-E", "-X", "utf8", "-B", "-S", "-m",
                           "scripts.evidence_lab." + name], cwd=ROOT, capture_output=True)
    if proc.returncode:
        raise RuntimeError(name + " failed\n" + proc.stderr.decode(errors="replace")[-1500:])
    return name


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=1, choices=(1, 2, 3))
    args = parser.parse_args()
    preflight()
    preflight_attribution()
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for name in pool.map(verify, CHECKS):
            print("PASS", name, flush=True)
    preflight()
    preflight_attribution()
    print("Verified screening, governance, calibration and feedback attribution without API calls.")


if __name__ == "__main__":
    main()
