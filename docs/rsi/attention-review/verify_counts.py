"""Check the archived projections offline. No network access."""
import json

import annual, orientation, probe, tally
from tally import need, digest, wire, ROOT


def read(name, pin):
    path = ROOT/name
    raw = path.read_bytes()
    need(not path.is_symlink() and digest(raw) == pin, "changed source")
    rows = list(map(json.loads, raw.splitlines()))
    need(b"".join(map(wire, rows)) == raw, "encoding")
    return rows


def check():
    first, = read("probe.jsonl", annual.FIRST)
    second, = read("schema.jsonl", orientation.SECOND)
    third, direct = read("orientation.jsonl", tally.ORIENTATION)
    examples = (first, second, third)
    for path, pin in (("INTERFACE.md", probe.PIN), ("SCHEMA.md", annual.SCHEMA),
                      ("ORIENTATION.md", orientation.ORIENTATION)):
        need(digest((ROOT/path).read_bytes()) == pin, "probe protocol")
    for row in (*examples, direct):
        need(row["origin"] and row["status"] == 200 and row["attempt"] == 1, "request")
    need(all(item["request"] == digest(probe.URL.encode()) and
             item["response"] == first["response"] for item in examples), "same examples")
    need(first["covered"] and first["valid_counts"] and
         second["failure"] == "ValueError" and second["singletons"] and not second["year_keys"]
         and second["objects"] == ["int"], "failed representation")
    need(third["integer_keys_match"] and third["checked_orientation"] and
         direct["all_years_known"] and direct["complete"] and direct["matched"], "annual mapping")
    read("tally.jsonl", "fdade57084a643b3455b796220a56117e8511a57e61cf8c31011ef3a6355a0ce")
    snapshot, = read("counts.json", "a12ff79b3f82daef67c82ca804501c2198c8d725f011fcd7dc02017e1faeef92")
    report = tally.run(False)
    need(report == snapshot and report["attempts"] == 51, "reconciliation")
    for k, result in report["inventory"].items():
        print(k, sum(result["years"].values()), result["union"])
    need(not report["sufficient"], "unexpected admission")
    print("No identifier screen")


if __name__ == "__main__":
    check()
