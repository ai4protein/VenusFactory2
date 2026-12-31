"""Public accounting, independent of the private numerical inputs and client process."""
from collections import Counter
from datetime import datetime
import sys

from archive_client import HERE, document, need, pack, put, sha
import edit_design as design

sys.path.insert(0, str(design.PREV))
import verify_usage as audit

OPEN = {"index", "utc", "event", "plan", "executable", "cases"}
END = {"index", "utc", "event", "plan", "executable", "started", "responses"}


def verify(phase, plan, ledger, closure, version, command):
    order = design.schedule(phase)
    need(plan["phase"] == ledger["phase"] == closure["phase"] == phase)
    need(set(ledger) == {"phase", "events", "responses", "accounting"})
    need(set(closure) == {"plan", "phase", "records", "arguments", "ledger"})
    need(sha(pack(plan)) == closure["plan"] and sha(pack(ledger)) == closure["records"])
    need(command == closure["arguments"] and audit.valid(command))
    need(version["requested"] == design.MODEL and version["effort"] == design.EFFORT)
    need(len(plan["order"]) == 36 and len(plan["evidence"]) == 108)
    need([list(v[0] for v in batch) for batch in plan["order"]] == order)
    need(set(plan["evidence"]) == {case for batch in order for case in batch})
    for details in plan["evidence"].values():
        sites = details["locations"]
        need(len(sites) == 6 and len({n for n, _, _ in sites}) == 6)
        need(sites == sorted(sites) and all(0 <= n < 384 and 1 <= t <= 5 and opt in (1, 2)
                                             for n, t, opt in sites))
        need(audit.valid(details["shown"]))
        need(set(details["counts"]) == {"harmful_install", "harmful_return", "missed", "other"})
        need(sum(details["counts"].values()) == 6 and
             all(type(n) is int and n >= 0 for n in details["counts"].values()))
    events, rows = ledger["events"], ledger["responses"]
    need(len(events) == 72 and len(rows) == 108 and len({r["receipt"] for r in rows}) == 108)
    need(sha(b"".join(map(pack, events))) == closure["ledger"])
    last = None
    for n, expected in enumerate(order):
        opened, finished = events[2*n:2*n + 2]
        three = rows[3*n:3*n + 3]
        need(set(opened) == OPEN and set(finished) == END)
        need(opened["event"] == "reserved" and finished["event"] == "terminal")
        need(opened["index"] == finished["index"] == n)
        need(opened["executable"] == finished["executable"] == version["executable"])
        need(opened["plan"] == finished["plan"] == closure["plan"])
        a, b = (datetime.fromisoformat(row["utc"]) for row in (opened, finished))
        need(a.utcoffset().total_seconds() == b.utcoffset().total_seconds() == 0)
        need((last is None or last <= a) and a <= b)
        last = b
        need(expected == [r["case"] for r in three] and finished["started"] == sorted(expected))
        need(opened["cases"] == plan["order"][n] == [[r["case"], r["request"]] for r in three])
        need(finished["responses"] == [sha(pack(r)) for r in three])
        for row in three:
            audit.assignment(row, version)
            need(row["pending"] is None and row["interruption"] is None and audit.valid(row["receipt"]))
            need(row["status"] in ("valid", "invalid_expression") and not row["issues"])
            need(row["version"] == version["cli"] and row["exit_code"] == 0)
    charges = ledger["accounting"]
    need(charges["phase"] == phase and set(charges["arms"]) == set(design.ARMS))
    audit.totals(rows, charges["aggregate"])
    for arm in design.ARMS:
        subset = [r for r in rows if r["case"].split("-")[2] == arm]
        need(len(subset) == 12)
        audit.totals(subset, charges["arms"][arm])
    sizes = [r["input_bytes"] for r in rows]
    need(min(sizes) == plan["shortest"] and max(sizes) == plan["longest"])
    need(len({r["request"] for r in rows}) == plan["unique"])
    return dict(phase=phase, closed=sha(pack(closure)), verified=len(rows), records=closure["records"],
                plan=closure["plan"], first=events[0]["utc"], last=events[-1]["utc"],
                classes=Counter(r["status"] for r in rows), requested=version["requested"], effort=version["effort"],
                total=charges["aggregate"]["measured"], unknown=charges["aggregate"]["missing"])


def examine(phase, digest):
    closure = document(HERE / ("closed_" + phase + ".lock"), digest)
    inputs = document(HERE / ("messages_" + phase + ".lock"), closure["plan"])
    records = document(HERE / ("charged_" + phase + ".json"), closure["records"])
    config = design.approved(inputs["signed"])
    version = document(design.PREV / "runtime.json", config["runtime"])
    result = verify(phase, inputs, records, closure, version, config["restricted"])
    if phase == "two":
        first = document(HERE / "verified_one.lock", inputs["earlier"])
        need(first["phase"] == "one" and first["verified"] == 108 and first["last"] <= result["first"])
        other = document(HERE / "messages_one.lock", first["plan"])
        need(other["signed"] == inputs["signed"] and other["earlier"] is None)
        prior = document(HERE / "charged_one.json", first["records"])
        need(len({r["receipt"] for item in (prior, records) for r in item["responses"]}) == 216)
    else:
        need(inputs["earlier"] is None)
    return result


def run(args):
    need(len(args) == 3 and args[0] in ("--record", "--check") and args[1] in design.STAGES)
    result = examine(args[1], args[2])
    print(result["phase"], result["verified"], result["classes"], result["total"], result["unknown"])
    target = HERE / ("verified_" + args[1] + ".lock")
    print("verified", put(target, pack(result), args[0] == "--record"))


if __name__ == "__main__":
    run(sys.argv[1:])
