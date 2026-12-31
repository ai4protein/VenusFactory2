"""Bind the two closed batches and apply a narrower client configuration prospectively."""
import json
import sys

import batch_review as first
from decision_trace import need
import history_book as h
from index_inputs import HERE, pack, read, sha, store
import issue_turns as driver
import restricted_delivery as limited
from verify_usage import FIRST, PLAN, assignment, totals

PREFIX = "e88ab915a4610cac0da9b14e85e8ce94fbee27c330c32035ed301132ef28b1b8"
ROWS = "c5cfe685b6ca887338fb5b318ad9afcfce8b11b1f74959bdb42311689e59e4da"
SIX = HERE / "six_slots.lock"
END = HERE / "delivery.lock"
METHODS = tuple(HERE / name for name in (
    "TOOL_EVENTS.md", "restricted_delivery.py", "test_restricted_delivery.py", "client_review.py",
    "verify_usage.py", "test_verify_usage.py", "client_features.json"))
EXCLUDED = (0, 3, 4)


def first_six(rows, events):
    need(len(rows) >= 6 and len(events) >= 4)
    need(sha(pack(rows[:6])) == ROWS and sha(b"".join(map(pack, events[:4]))) == PREFIX)
    original = h.client.a.read(first.LOCK, FIRST)
    need(h.client.a.fixed(first.AMENDMENT) == original["files"])
    need(sha(pack(rows[:3])) == original["three_projections"])
    need(sha(b"".join(map(pack, events[:2]))) == original["ledger"])
    need(events[3]["started"] == original["next_batch"])
    totals(rows[:3], original["budget"])
    review = []
    for j, record in enumerate(rows[:6]):
        need(record["case"] == f"index25-{j:02}-shared-1" and record["exit_code"] == 0)
        need(record["interruption"] is record["pending"] is None)
        issue = j in EXCLUDED
        need(record["status"] == ("failed_delivery" if issue else "valid"))
        need(record["issues"] == (["unexpected_tool"] if issue else []))
        need((record["rule"] is None) == issue)
        review.append({k: v for k, v in record.items() if k != "rule"})
    need(h.total(rows[:6])["totals"]["total_tokens"] == 179609)
    need(h.cutoff(rows[:3]) and h.cutoff(rows[3:6]))
    return review


def conditions(state, rows, events, probe):
    need(first.ORIGINAL == PLAN and probe["executable"] == first.BINARY)
    curated = first_six(rows, events)
    need(len(rows) == 6 and len(events) == 4 and state.index == 2)
    need(not h.cutoff([record for record in rows if record["rule"]]))
    for b in range(12):
        for name in h.w.ARMS:
            seq = state.actions[b, name]
            if b < 6:
                need(h.w.submitted(seq) == [rows[b]["rule"]])
            else:
                need(not seq)
    remaining = [job.key for group in state.jobs[2:] for job in group]
    need(len(remaining) == len(set(remaining) - set(state.audit)) == 150)
    need(remaining[:3] == [job.key for job, _ in state.next()])
    need(len([k for k in remaining if "shared" in k]) == 6)
    check = h.client.a.read(HERE / "client_features.json")
    need(check["executable"] == first.BINARY and check["arguments"] == list(limited.COMMAND))
    need(set(check["disabled"]) == {"shell_tool", "multi_agent", *limited.DISABLED})
    need(check["feature_check"] and check["help_check"])
    return dict(plan=PLAN, binary=first.BINARY, original_stop=FIRST, ledger=PREFIX, projection=ROWS,
                charged=curated, usage=h.total(rows), excluded=[rows[k]["case"] for k in EXCLUDED],
                first_unsent=remaining[:3], remaining=len(remaining), remaining_sha256=sha(pack(remaining)),
                arguments=list(limited.COMMAND), client_hash=limited.STAMP, files=h.client.a.fixed(METHODS))


def check_events(receipt, was_restricted):
    if not was_restricted:
        need("client_arguments" not in receipt and "rejected_categories" not in receipt)
        return []
    need(receipt["client_arguments"] == limited.STAMP)
    tagged = [t for k, t in receipt["events"] if k == "unexpected_item"]
    observed = receipt.get("rejected_categories", [])
    need(bool(tagged) == ("unexpected_tool" in receipt["problems"]))
    need([row[0] for row in observed] == tagged)
    for _, phase, kind, label, result in observed:
        need(phase in ("item.started", "item.completed", "unknown"))
        need(kind in first.ITEMS or kind == "unclassified")
        need(label in limited.LABELS or label == "unspecified")
        need(result in ("completed", "failed", "in_progress", "declined", "cancelled", "unspecified"))
    return observed


def verify_calls(rows, events, version, amended):
    """Check only committed terminal records. The original writer reconstructs all prompts."""
    need(len(rows) % 3 == 0 and len(events) * 3 == 2 * len(rows))
    first_six(rows, events)
    location = h.location()
    notes, hashes = [], []
    for k, row in enumerate(rows):
        assignment(row, version)
        if row["receipt"] is None:
            need(k >= 6 and row["interruption"] and row["status"] == "failed_delivery")
            hashes.append(None)
            continue
        f = location / (row["case"] + ".json")
        payload = json.loads(read(f, row["receipt"]))
        observed = check_events(payload, k >= 6)
        if k < 6:
            need((row["rule"] is None) == bool(payload["problems"]))
        if observed:
            need(row["rule"] is None)
            notes.append([row["case"], observed])
        hashes.append(payload.get("client_arguments", sha(pack(version["arguments"]))))
    return dict(phase=amended, prefix=PREFIX, ledger=sha(b"".join(map(pack, events))),
                records=sha(pack(rows)), per_slot=hashes, new_rejections=notes,
                original=h.total(rows[:6]), restricted=h.total(rows[6:]))


def run(args):
    need(len(args) == 2 and h.client.a.hexadecimal(args[1]))
    mode, key = args
    need(mode in ("--bind", "--ready", "--dispatch", "--collect", "--recheck"))
    create = mode == "--bind"
    closed = mode in ("--collect", "--recheck")
    if not closed:
        driver.earlier()
        h.client.a.clear((END, *(HERE / name for name in
                           ("routes.lock", "review.lock", "target.lock", "results.lock"))))
    if create:
        need(key == PLAN)
        h.client.a.clear((SIX,))
    if mode == "--collect":
        h.client.a.clear((END,))
    files = h.authorized()
    reads = [*files, *(h.home() / k for k in h.FILES), h.PROBE, h.PLAN,
             first.LOCK, *first.AMENDMENT, *METHODS]
    writes = (SIX,) if create else (END,) if mode == "--collect" else ()
    if not create:
        reads.append(SIX)
    if mode == "--recheck":
        reads.append(END)
    meter = h.client.runtime()
    gate = limited.RestrictedGate(meter) if mode in ("--ready", "--dispatch") else None
    h.protect(reads, writes, receipts=True, dispatch=gate.process if gate is not None else None)
    state = h.locked(PLAN, files)
    probe = h.client.a.read(h.PROBE)
    folder = h.location()
    ledger = folder / h.EVENTS
    need((folder / "run.lock").is_file())
    with h.exclusive(folder / "run.lock"):
        if not closed:
            read(ledger, PREFIX)
        rows = driver.verify(meter, state, PLAN, probe["executable"])
        events = h.lines(ledger)
        if closed:
            need(len(rows) == 156 and state.index == 52)
            if mode == "--recheck":
                key = h.client.a.read(END, key)["phase"]
            record = h.client.a.read(SIX, key)
            need(record["files"] == h.client.a.fixed(METHODS) and record["client_hash"] == limited.STAMP)
            verify = pack(verify_calls(rows, events, probe, key))
            store(END, verify, mode == "--collect")
            print("verified assigned client configurations", len(rows), sha(verify))
            return
        summary = pack(conditions(state, rows, events, probe))
        if create:
            store(SIX, summary, True)
            print("closed initial deliveries", len(rows), "commitment", sha(summary))
            return
        need(read(SIX, key) == summary)
        current = gate.probe()
        need(current == dict(probe, arguments=list(limited.COMMAND)) and gate.turns == 0)
        need(read(ledger, PREFIX))
        print("reviewed", len(rows), "charged", 156 - len(rows), "unsent", limited.STAMP, flush=True)
        if mode == "--ready":
            return
        gate.started.update(row["case"] for row in rows)
        need(len(gate.started) == 6 and not gate.allowed)
        wrapped = limited.monitor(meter, lambda *x: print("rejected item", *x, flush=True))
        driver.conduct(wrapped, gate, state, PLAN, probe["executable"])
        need(len(gate.started) <= 156 and gate.turns <= 150 and state.index == 52)


if __name__ == "__main__":
    run(sys.argv[1:])
