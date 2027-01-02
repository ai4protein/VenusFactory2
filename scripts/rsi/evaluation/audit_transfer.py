"""Check the interrupted revision study from public records, offline and without NumPy."""
from collections import Counter
from datetime import datetime, timedelta
import hashlib
import json
import math
from pathlib import Path
import re
import sys


ROOT = Path(__file__).resolve().parents[3]
STUDY = Path("docs/rsi/revision-transfer")
AREA = ROOT/STUDY
STOP = "8b653a09abef4ab327752c60fd205c97960c49268b980189d928d6d897201f73"
CONTACT_QUERY = "de1de2fcff096c1cb6e996946f2e8eafb713aa72f5a4f8dcd146144fa0061fe3"
METHODS = "0db30f8d3339f2cb66aa4ca948d4ca30befcb52b615b7b9806fee4b4803fe7ab"
COUNTERS = ("input_tokens", "output_tokens", "total_tokens", "cached_input_tokens", "reasoning_output_tokens")


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def compact(obj):
    return (json.dumps(obj, sort_keys=True, allow_nan=False, separators=(",", ":"))+"\n").encode("ascii")


def read(name, expected):
    item = AREA/name
    need(item.resolve() == item and item.is_file(), "Missing or redirected file "+name)
    raw = item.read_bytes()
    need(sha(raw) == expected, "Different digest for "+name)
    return json.loads(raw)


def time(value):
    date = datetime.fromisoformat(value)
    need(date.utcoffset() == timedelta(0), "Expected UTC")
    return date


def check_slots(record, design, packet):
    need(record["status"] == "stopped before first model launch", "Unexpected disposition")
    need(record["generation"] == packet["generation"] == 1, "Wrong generation")
    need(record["design"] == packet["signature"], "Unrelated packet")
    need(design["inputs"]["restricted"] == record["arguments"], "Different client")
    need((design["blocks"], design["batch"], design["requested"], design["effort"]) ==
         (9, 3, "gpt-6.3-astra", "ultra"), "Wrong schedule")
    need((design["seconds"], design["input_bytes"], design["reply_chars"]) ==
         (1200, 24000, 8000), "Wrong limits")
    schedule = design["order"]
    need([len(stage) for stage in schedule] == [3, 12, 12, 12, 12], "Missing batch")
    for generation, stage in enumerate(schedule, 1):
        arms = ["shared"] if generation == 1 else ["matched", "ordinary", "displaced", "withheld"]
        labels = [f"alert36-{i:02d}-{a}-{generation}" for a in arms for i in range(9)]
        need(all(len(trio) == 3 for trio in stage), "Incomplete trio")
        need(sorted(k for trio in stage for k in trio) == sorted(labels), "Missing assignment")
    need([[k for k, _ in trio] for trio in packet["order"]] == schedule[0], "Wrong first packet")
    need(packet["previous"] is None and packet["different"] == 1, "Unexpected G1 history")
    need(len({v for trio in packet["order"] for _, v in trio}) == 1, "G1 was not shared")
    need(record["scheduled"] == design["slots"] == sum(map(len, schedule))*3 == 153, "Budget mismatch")
    need((record["reserved"], record["unreserved"], record["launched"], record["scored"]) ==
         (3, 150, 0, 0), "Unexpected work after stopping")
    need(len(record["events"]) == 2, "Missing or repeated ledger event")
    start, end = record["events"]
    need(start["event"] == "reserved" and end["event"] == "terminal", "Unclosed reservation")
    need(start["index"] == end["index"] == 0 and start["cases"] == packet["order"][0], "Wrong trio")
    need(start["plan"] == end["plan"] == record["packet"], "Wrong order")
    need(start["executable"] == end["executable"] and end["started"] == [], "Launch record changed")
    need(sha(b"".join(map(compact, record["events"]))) == record["ledger"], "Changed ledger")


def check_attempts(record, packet):
    start, end = record["events"]
    rows = record["rows"]
    need(len(rows) == len(record["diagnostics"]) == 3, "Missing failure")
    need(len({r["receipt"] for r in rows}) == 3, "Reused receipt")
    for (key, digest), row, diag in zip(start["cases"], rows, record["diagnostics"], strict=True):
        need(key == diag["id"] == row["case"] and row["request"] == digest, "Case mismatch")
        need(re.fullmatch("[0-9a-f]{64}", row["receipt"]), "Invalid receipt digest")
        need(time(start["utc"]) <= time(diag["started"]) <= time(diag["finished"]) <= time(end["utc"]),
             "Failure outside reservation")
        need(row["input_bytes"] == packet["shortest"] == packet["longest"], "Wrong packet length")
        need(row["requested"] == "gpt-6.3-astra" and row["effort"] == "ultra", "Wrong request")
        need(row["confirmed_model"] is False and row["confirmed_effort"] is False, "False confirmation")
        need(row["status"] == "failed_delivery" and row["issues"] == ["transport_exception"] and
             diag["exception_type"] == "PermissionError", "Incorrect failure type")
        need(row["source"] == "unknown" and row["usage"] == dict.fromkeys(COUNTERS), "Usage imputed")
        need(all(row[k] is None for k in ("version", "cost_usd", "rule", "response_chars", "pending",
                                           "interruption", "exit_code")), "Unexpected response")
        need(row["reconnects"] == 0 and 0 <= row["seconds"] < 1200, "Invalid timing")
    need(end["responses"] == [sha(compact(row)) for row in rows], "Changed response projection")
    measured = dict.fromkeys(COUNTERS)
    measured.update(seconds=round(math.fsum(r["seconds"] for r in rows), 8), reconnects=0, cost_usd=None)
    missing = {k: 3 if v is None else 0 for k, v in measured.items()}
    expected = dict(n=3, totals=measured, measured=measured, missing=missing, confirmed_effort=0,
                    confirmed_model=0, versions={"missing": 3}, errors={"transport_exception": 3},
                    response_status={"failed_delivery": 3}, exits={"None": 3}, sources={"unknown": 3})
    need(compact(record["charges"]) == compact(expected), "Missing data or totals changed")


def check_development(gate, allocation):
    need(gate["admitted"] is True and not gate["failures"], "Development gate")
    need(allocation["sufficient"] is True and not allocation["failures"], "Allocation gate")
    sizes = [allocation["fit"], allocation["bank"], *allocation["teaching"]]
    need(len(sizes) == 6 and sizes[0] >= 60 and sizes[1] >= 30 and min(sizes[2:]) >= 40, "Small split")
    for pair, n, minimum in zip(gate["events"], sizes, (16, 0, 6, 6, 6, 6), strict=True):
        need(len(pair) == 2 and min(pair) >= minimum and sum(pair) == n, "Development events")
    waves = gate["counts"]
    need(len(waves) == 4, "Missing wave")
    for n, wave in zip(sizes[2:], waves, strict=True):
        need(all(type(v) is int and 0 <= v <= n for v in wave.values()), "Impossible count")
        need(wave["install_offered"] == n, "Missing menu")
        for a in ("install", "return"):
            offered, chosen = wave[a+"_offered"], wave[a+"_chosen"]
            need(wave[a+"_benefit"]+wave[a+"_harm"] <= offered, "Overlapping gains and losses")
            need(wave[a+"_mistake"] <= min(chosen, wave[a+"_harm"]), "Impossible error")
            need(wave[a+"_refused"] <= min(wave[a+"_benefit"], wave["keep_mistake"]), "Impossible miss")
        need(wave["keep_mistake"] <= wave["install_refused"]+wave["return_refused"], "Missed union")
        need(wave["keep_mistake"]+wave["install_chosen"]+wave["return_chosen"] <= n, "Overcount")
    totals = sum(map(Counter, waves), Counter())
    for key in ("install_harm", "install_benefit", "return_harm", "return_benefit"):
        need(totals[key] >= 12 and sum(w[key] > 0 for w in waves) >= 3, "Insufficient opportunities")
    for key in ("install_mistake", "keep_mistake", "return_mistake"):
        need(totals[key] > 0, "Missing development error")
    for item in allocation["evaluation"].values():
        need(item["targets"] >= 230 and len(item["months"]) >= 24 and item["groups"] >= 60 and
             item["unfilled"] == 0 and item["observations"] == 4*item["groups"], "Incomplete holdout")
    return {k: totals[k+"_mistake"] for k in ("install", "keep", "return")}


def check_intake(design, parts, files, reader):
    """The allocation includes collection_audit.py from the earlier study."""
    catalog = read("collection.json", design["collection"])
    selection = read("eligibility.json", parts["eligibility"])
    need(catalog["manifest"] == selection["source"], "Unrelated intake")
    names = {"identity.py", "source.py", "receipts.py", "schema.py", "split_check.py",
             "screen.py", "PRIOR.md", "SAMPLING.md", "alias_bridge.py", "collection_audit.py",
             "history.json"}
    methods = selection["methods"]
    need(methods == {k: files[(STUDY/k).as_posix()] for k in names}, "Changed intake method")
    need(catalog["source"] == {k: methods[k] for k in ("SAMPLING.md", "receipts.py", "source.py")},
         "Reader mismatch")
    links, allocation = selection["linkage"], selection["allocation"]
    need(links["unique_pairs"]+links["extra_rows"] == catalog["versions"], "Row totals")
    need(selection["first_topic"].keys() <= allocation["evaluation"].keys(), "Unexpected topic")
    need(reader.counts(selection["first_topic"]) <= links["retained"], "Excess title count")
    history = read("history.json", methods["history.json"])
    need(sorted(links["hits"]) == history["all_sources"], "Missing previous input")
    reader.verify_linkage(links, allocation)
    reader.verify_totals(allocation)
    return reader.verify_pages(catalog), links, allocation


def audit():
    record = read("interruption.json", STOP)
    design = read("design.lock", record["design"])
    packet = read("packet_g1.lock", record["packet"])
    check_slots(record, design, packet)
    check_attempts(record, packet)
    gate = read("admission.json", design["admission"])
    parts = read("partitions.json", design["partition"])
    need(gate["partition"] == design["partition"], "Partition mismatch")
    need(set(parts["contents"]) == {"teaching.local", "support.local", "targets.local"}, "Split changed")
    demo = read("simulation_followup.json", design["practice"])
    need(demo["synthetic"] is True and demo["requests"] == 0 and demo["sources"] == design["inputs"],
         "Unexpected rehearsal")
    need(not any(AREA.glob("charges_g*.json")) and not any(AREA.glob("verified_g*.lock")) and
         not (AREA/"packet_g2.lock").exists() and not (AREA/"prediction.lock").exists(), "Later stages present")
    sys.path.insert(0, str(AREA))
    try:
        import prepare
        import intake_readback
        import source
        for module in (prepare, source, intake_readback):
            need(Path(module.__file__).resolve().parent == AREA, "Unexpected helper")
        files = {p.as_posix(): sha(data) for p, data in prepare.inputs().items()}
        need(sha(compact(files)[:-1]) == METHODS, "Changed method archive")
        need(all(files.get(k) == v for k, v in design["inputs"]["files"].items()), "Design sources")
        need(files[STUDY.as_posix()+"/ADMISSION.md"] == gate["method"], "Admission rules changed")
        summary, links, roster = check_intake(design, parts, files, intake_readback)
    finally:
        sys.path.pop(0)
    errors = check_development(gate, roster)
    contact = record["contact"]
    need(contact["query"] == CONTACT_QUERY and contact["works"] == links["works"], "Contact inventory")
    return dict(works=links["works"], retained=links["retained"], pages=summary["pages"],
                development_errors=errors, held_out={k: r["targets"] for k, r in roster["evaluation"].items()},
                scheduled=design["slots"], reserved=record["reserved"], launched=record["launched"],
                unreserved=record["unreserved"], unknown_token_totals=record["charges"]["missing"]["total_tokens"],
                scored=record["scored"], status=record["status"])


if __name__ == "__main__":
    print(json.dumps(audit(), sort_keys=True))
