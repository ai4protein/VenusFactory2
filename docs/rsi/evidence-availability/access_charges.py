"""Sequential public ledger check. No raw messages, receipts or journal labels required."""
from datetime import datetime
from pathlib import Path
import sys

from availability import document, need, pack, put, sha
import access_contract as contract
import access_schema as schema

sys.path.insert(0, str(contract.prior.PREV))
try:
    import verify_usage as audit
finally:
    sys.path.pop(0)
need(Path(audit.__file__).resolve() == contract.prior.PREV / "verify_usage.py")
OPEN = {"index", "utc", "event", "plan", "executable", "cases"}
END = {"index", "utc", "event", "plan", "executable", "started", "responses"}


def audit_round(g, plan, data, proof, settings, arguments, *, after=None):
    groups = schema.groups(g)
    count = len(groups)*3
    arms = ["shared"] if g == 1 else schema.CONDITIONS
    need(data["generation"] == proof["generation"] == plan["generation"] == g)
    need(set(data) == {"generation", "responses", "events", "charges"})
    need(set(proof) == {"plan", "generation", "records", "arguments", "ledger"})
    need(proof["arguments"] == arguments and proof["plan"] == sha(pack(plan)))
    need(proof["records"] == sha(pack(data)))
    need(len(plan["order"]) == len(groups) and len(plan["details"]) == count)
    need([[case for case, _ in row] for row in plan["order"]] == groups)
    need(settings["requested"] == "gpt-6.3-astra" and settings["effort"] == "ultra")
    rows, events = data["responses"], data["events"]
    need(count == len(rows) == len({r["receipt"] for r in rows}))
    need(len(events) == 2*len(groups) and sha(b"".join(map(pack, events))) == proof["ledger"])
    for i, names in enumerate(groups):
        batch = rows[3*i:3*i+3]
        left, right = events[2*i:2*i+2]
        need(set(left) == OPEN and set(right) == END)
        need(left["index"] == right["index"] == i and left["plan"] == right["plan"] == proof["plan"])
        need(left["event"] == "reserved" and right["event"] == "terminal")
        need(left["executable"] == right["executable"] == settings["executable"])
        start, end = [datetime.fromisoformat(x["utc"]) for x in (left, right)]
        need(start.utcoffset().total_seconds() == end.utcoffset().total_seconds() == 0)
        need((after is None or after <= start) and start <= end)
        after = end
        need(left["cases"] == plan["order"][i] == [[r["case"], r["request"]] for r in batch])
        need([r["case"] for r in batch] == names and right["started"] == sorted(names))
        need(right["responses"] == [sha(pack(r)) for r in batch])
        for row in batch:
            audit.assignment(row, settings)
            need(row["pending"] is row["interruption"] is None and audit.valid(row["receipt"]))
            need(row["status"] in ("valid", "invalid_expression") and row["issues"] == [])
            need(row["version"] == settings["cli"] and row["exit_code"] == 0)
            need((row["rule"] is None) == (row["status"] == "invalid_expression"))
            if row["rule"] is not None:
                schema.parser.canonical(row["rule"])
            need(row["usage"]["total_tokens"] is not None and row["source"] in ("reported", "summed"))
            need(type(row["reconnects"]) is int and row["reconnects"] >= 0)
    sizes = [r["input_bytes"] for r in rows]
    need(plan["shortest"] == min(sizes) and plan["longest"] == max(sizes))
    need(plan["different"] == len({r["request"] for r in rows}))
    need(g != 1 or plan["different"] == 1)
    account = data["charges"]
    need(set(account) == {"all", "arm"} and set(account["arm"]) == set(arms))
    audit.totals(rows, account["all"])
    for a in arms:
        subset = [r for r in rows if r["case"].split("-")[2] == a]
        need(len(subset) == 12)
        audit.totals(subset, account["arm"][a])
    return dict(generation=g, assignments=count, closure=sha(pack(proof)), records=proof["records"],
                signature=plan["signature"], programs=sha(pack([[x["case"], x["rule"]] for x in rows])),
                tokens=account["all"]["measured"]["total_tokens"],
                status=account["all"]["response_status"], end=events[-1]["utc"])


def earlier(g, sig, token, protocol):
    """Read the exact preceding sequence, including failed numerical proposals."""
    settings = document(contract.prior.PREV/"runtime.json", protocol["inputs"]["runtime"])
    visits, index = [], g-1
    while index:
        packet, numbers, delivery, verified = contract.files(index)
        decision = document(verified, token)
        proof = document(delivery, decision["closure"])
        plan = document(packet, proof["plan"])
        need(plan["signature"] == sig and plan["generation"] == index)
        visits.append((index, plan, document(numbers, proof["records"]), proof, decision))
        token = plan["previous"]
        index -= 1
    need(token is None)
    output, last = [], None
    for i, plan, data, proof, decision in reversed(visits):
        need(decision == audit_round(i, plan, data, proof, settings, protocol["inputs"]["restricted"], after=last))
        output.extend(data["responses"])
        last = datetime.fromisoformat(decision["end"])
    need(len({r["receipt"] for r in output}) == len(output))
    return output, last


def run(args):
    need(len(args) == 3 and args[0] in ("--record", "--check") and args[1] in "12345" and len(args[1]) == 1)
    mode, number, key = args
    g = int(number)
    packet, numbers, delivery, verified = contract.files(g)
    proof = document(delivery, key)
    plan = document(packet, proof["plan"])
    sig = plan["signature"]
    protocol = contract.locked(sig)
    inputs = protocol["inputs"]
    settings = document(contract.prior.PREV/"runtime.json", inputs["runtime"])
    past, last = earlier(g, sig, plan["previous"], protocol)
    data = document(numbers, proof["records"])
    decision = audit_round(g, plan, data, proof, settings, inputs["restricted"], after=last)
    seen = past+data["responses"]
    need(len({r["receipt"] for r in seen}) == len(seen))
    print("decoded", g, decision["status"], "tokens", decision["tokens"])
    print("verified", put(verified, pack(decision), mode == "--record"))


if __name__ == "__main__":
    run(sys.argv[1:])
