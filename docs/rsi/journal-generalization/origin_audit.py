"""Verify only the public four-wave archive and the recorded version comparison."""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ORIGIN = HERE.parent / "journal-transfer"
DEPOT = ORIGIN.parents[2]
ARMS = ("matched", "reassigned", "absent")
BASE = "c1f5bd685588cbcec0e76ca993471008915334a002453731166dd20407e79017"
LAUNCH = "29cfa61f3fffe4b146629b7675707136e6c400873878c4f0d8cdab28d31464ba"
BETA = "bda3dd186ae9aadd2d28ef13cc457fdea60667ea9cb3cff0da2dc98a84a233e2"
ROSTER = "47994739443dbfdbd3aece19fa555636a8d51335fe6ffdee4dd59624d3e4d3c0"
FROZEN = ("attempts.jsonl", "drafts.json", "errors.json", "ledger.lock", "reports.json", "requests.jsonl")
COUNTS = (
    "cached_input_tokens", "input_tokens", "output_tokens", "reasoning_output_tokens", "total_tokens"
)


def ensure(ok, why="inconsistent study record"):
    if not ok:
        raise ValueError(why)


def pin(path):
    ensure(path.resolve() == path.absolute() and path.is_file() and not path.is_symlink())
    return sha256(path.read_bytes()).hexdigest()


def locked(path, digest):
    ensure(pin(path) == digest)
    return json.loads(path.read_bytes())


def sealed():
    absent = [
        ORIGIN / x
        for x in (
            "teacher.json", "support.json", "extra.json", "test.json", "evaluation.lock",
            "unused.json", "successor.lock", "successor_packet.json", "successor_archive.lock",
            "actions.lock", "outcomes.json", "terminal.lock",
        )
    ]
    absent.append(DEPOT.parent / "journal-transfer-successor-receipts")
    ensure(all(not p.exists() and not p.is_symlink() for p in absent), "origin scope changed")


def source():
    sealed()
    archive = locked(ORIGIN / "transfer_archive.lock", BASE)
    ensure(archive["advance"] is True and archive["method"] == pin(ORIGIN / "transfer.lock"))
    files = [ORIGIN / ("transfer_" + f) for f in FROZEN]
    ensure(archive["outputs"] == {f.relative_to(DEPOT).as_posix(): pin(f) for f in files})
    account = json.loads(files[1].read_bytes())
    proof = account["accounting"]
    for flag in ("metered", "turn_integrity", "advance", "support"):
        ensure(proof[flag] is True)
    ensure(proof["ambiguous_slots"] == [])
    requests = [json.loads(x) for x in files[-1].read_bytes().splitlines()]
    events = [json.loads(x) for x in files[0].read_bytes().splitlines()]
    return requests, account["logs"], events, proof["account"]


def observed():
    spec = locked(ORIGIN / "launch.json", LAUNCH)
    item = json.loads((HERE / "client_comparison.json").read_bytes())
    ensure(item["client_label"] == spec["cli"])
    ensure(item["protocol"] == LAUNCH and item["fixed_hash"] == spec["binary_sha256"])
    ensure(item["probe_count"] == 3 and item["request_count"] == 0)
    ensure(item["differences"] == ["binary_sha256"])
    ensure(item["measured_hash"] != item["fixed_hash"])
    return spec["cli"]


def summary(requests, logs, attempts, accounts, version):
    slots = {
        f"transfer-{b}-{a}-{g}": (b, a, g)
        for b in range(8) for a in ARMS for g in range(1, 5)
    }
    ensure(len(requests) == len(logs) == len(slots) == 96 and len(attempts) == 192)
    ensure({r["case"] for r in requests} == {r["case"] for r in logs} == set(slots))
    states = {k: [] for k in slots}
    for event in attempts:
        states[event["name"]].append(event["event"])
    by_slot = {r["case"]: r for r in logs}
    ensure(len(set(r["receipt_digest"] for r in requests)) == 96)
    for r in requests:
        case = r["case"]
        b, a, g = slots[case]
        row = by_slot[case]
        ensure((row["block"], row["arm"], row["generation"]) == (b, a, g))
        ensure(row["status"] == r["status"] and states[case] == ["reserved", r["status"]])
        ensure(r["deadline"] == 1200 and r["version"] == version)
        ensure((r["requested"], r["effort"]) == ("gpt-6.3-astra", "ultra"))
        usage = r["usage"]
        ensure(set(usage) == set(COUNTS) and all(type(x) is int and x >= 0 for x in usage.values()))
        ensure(usage["input_tokens"] + usage["output_tokens"] == usage["total_tokens"])
        ensure(usage["cached_input_tokens"] <= usage["input_tokens"])
        ensure(usage["reasoning_output_tokens"] <= usage["output_tokens"])
    report = {}
    for arm in (*ARMS, "all"):
        base = [r for r in requests if arm == "all" or slots[r["case"]][1] == arm]
        counts = Counter(r["status"] for r in base)
        totals = {k: sum(r["usage"][k] for r in base) for k in COUNTS}
        checks = dict(
            attempted=len(base), status=counts, totals=totals,
            missing_cost=sum(r["cost_usd"] is None for r in base),
            model_confirmations=sum(r["observed_model"] for r in base),
            effort_confirmations=sum(r["observed_effort"] for r in base),
            reconnects=sum(r["reconnections"] for r in base),
        )
        ensure(all(accounts[arm][k] == v for k, v in checks.items()))
        waves = []
        for g in range(1, 5):
            trial = [r for r in base if slots[r["case"]][2] == g]
            ensure(len(trial) == (24 if arm == "all" else 8))
            waves.append(dict(
                generation=g,
                attempts=len(trial),
                valid=sum(r["status"] == "valid" for r in trial),
                tokens=sum(r["usage"]["total_tokens"] for r in trial),
            ))
        report[arm] = dict(**checks, waves=waves)
    return dict(archive=BASE, counts=report,
                invalid=sorted(r["case"] for r in requests if r["status"] != "valid"))


def receipt():
    record = summary(*source(), observed())
    sealed()
    return json.dumps(record, sort_keys=True, indent=2, ensure_ascii=True) + "\n"


if __name__ == "__main__":
    path = HERE / "origin_counts.json"
    data = receipt().encode("ascii")
    if sys.argv[1:] == ["--write"]:
        with path.open("xb") as out:
            out.write(data)
    else:
        ensure(sys.argv[1:] == ["--check"])
    ensure(pin(path) == sha256(data).hexdigest())
    print("Prior archive matches. No later openings.", pin(path))
