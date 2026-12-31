"""Reconcile both client configurations from public projections. No provider access."""
import sys

from verify_usage import FIRST, PLAN, artifact, check, digest, encode, order, sources, totals, valid

SIX = "0ec3e0b3219b287df09abfa9eaad463191a0f9361ac92cc7715669c43c41a7db"


def earlier():
    plan = artifact("writers.lock", PLAN)
    client = artifact("runtime.json", plan["runtime"])
    first = artifact("first_batch.lock", FIRST)
    six = artifact("six_slots.lock", SIX)
    check(six["plan"] == PLAN and six["original_stop"] == FIRST)
    check(first["binary"] == six["binary"] == client["executable"])
    sources(six["files"])
    check(six["client_hash"] == digest(encode(six["arguments"])))
    options = client["arguments"]
    restricted = six["arguments"]
    check(options[-1] == restricted[-1] == "-" and restricted[:len(options) - 1] == options[:-1])
    check(restricted[len(options) - 1:len(options) + 3] ==
          ["--web-search", "disabled", "--no-subagents", "--no-read-memories"])
    remaining = [case for batch in order()[2:] for case in batch]
    check(six["remaining"] == len(remaining) and six["first_unsent"] == remaining[:3])
    check(six["remaining_sha256"] == digest(encode(remaining)))
    check(six["excluded"] == [order()[k // 3][k % 3] for k in (0, 3, 4)])
    return six, client


def confirm(rows, events, seal, phase, runtime):
    check(len(rows) == 156 and len(events) == 104 and seal["phase"] == SIX)
    check([r["case"] for r in rows] == [v for block in order() for v in block])
    check(phase["charged"] == [{k: v for k, v in row.items() if k != "rule"} for row in rows[:6]])
    check([r["case"] for r in rows[:6] if r["rule"] is None] == phase["excluded"])
    check(all(r["issues"] == (["unexpected_tool"] if r["case"] in phase["excluded"] else []) for r in rows[:6]))
    check(phase["projection"] == digest(encode(rows[:6])))
    check(phase["ledger"] == seal["prefix"] == digest(b"".join(map(encode, events[:4]))))
    check(seal["ledger"] == digest(b"".join(map(encode, events))) and seal["records"] == digest(encode(rows)))
    check(phase["usage"] == seal["original"])
    totals(rows[:6], seal["original"])
    totals(rows[6:], seal["restricted"])
    one = digest(encode(runtime["arguments"]))
    two = phase["client_hash"]
    check(one != two)
    expected = [None if r["receipt"] is None else one if j < 6 else two for j, r in enumerate(rows)]
    check(expected == seal["per_slot"])
    rejected = [row["case"] for row in rows[6:] if "unexpected_tool" in row["issues"]]
    check(rejected == [key for key, details in seal["new_rejections"] if details])
    check(len(rejected) == len(seal["new_rejections"]))
    check(all(row["rule"] is None for row in rows if row["case"] in rejected))
    return len(rejected)


def run(argv):
    check(len(argv) == 2 and all(valid(k) for k in argv))
    base = artifact("authoring.lock", argv[0])
    stamp = artifact("delivery.lock", argv[1])
    check(base["plan"] == PLAN)
    records, events = [artifact(k, base["records"][k]) for k in ("slots.jsonl", "events.jsonl")]
    blocked = confirm(records, events, stamp, *earlier())
    print("Client configurations verified. Six original, 150 restricted. Additional tool rejections", blocked)


if __name__ == "__main__":
    run(sys.argv[1:])
