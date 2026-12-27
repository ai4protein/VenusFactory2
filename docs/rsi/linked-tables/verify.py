"""Offline public numerical replay. Run from a checkout with LF line endings."""
import json

import approvals
import historical
import recount
from source import ROOT, need, pack, sha


def read(name):
    return (ROOT/name).read_bytes()


def verify():
    pins = json.loads(read("manifest.json"))
    need(set(pins) == {"observations.json", "analysis.json", "resources.json", "losses.json",
                       "historical.json", "approvals.json"})
    need(pins == {k: sha(read(k)) for k in pins})
    raw = json.loads(read("observations.json"))
    need(sha(pack(raw["sources"])) == "7bbd219a959dc1103ff115b6939ffd99b9d4d544cdbf81e878fbf0209397cb2e")
    need(raw["roster"]["digest"] == "38186ccbcb216ddcc2b68154c9eb98b2a65a52a7ff7d698bd82e62364a5f6f48")
    need(raw["roster"]["returned"] == raw["roster"]["hits"])
    funds = json.loads(read("resources.json"))
    losses = json.loads(read("losses.json"))
    for label, d in [("loss_audit",losses), ("primary",raw)]:
        part = funds["phases"][label]
        for k in ("events","failures"):
            need(d[k] == part[k])
        need(sum(v.get("failed", 0) for v in d["events"].values()) == len(part["failed_attempts"]))
    need(sum(losses["structure"].values()) == losses["expected"])
    need(funds["tokens"] == funds["model_calls"] == 0)
    for key, method in (("analysis.json", recount), ("historical.json", historical),
                        ("approvals.json", approvals)):
        need(method.calculate() == read(key))
    verdict = json.loads(read("analysis.json"))["summary"]
    print("Selected", raw["selected"], "complete", verdict["complete"], "advance", verdict["advance"])
    print("Observed author components", verdict["components"], "largest", verdict["largest"])
    print("All public numerical replays match")
    print(sha(pack(pins)))


if __name__ == "__main__":
    verify()
