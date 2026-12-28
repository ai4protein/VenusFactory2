"""Offline integrity, title-grid diagnostics and replay of all writer decisions."""
import json
from pathlib import Path

from library import HERE
from access import need, pack, sha
import behavior
import inventory
import study

PIN = "41e88c98e1c127a05964e1237c3ca052a1c1429a70d44cf28157620d85cbf427"
RUN = "935ebd0d13fff412dcc4ff4bf5abc180821c0704606fb7f0669ee907f58db17c"


def read(name):
    raw = (HERE/name).read_bytes()
    item = json.loads(raw)
    need(pack(item)==raw)
    return item


def samples():
    need(study.sample.pin()==PIN and study.methods()==RUN)
    earlier = read("stopped.json")
    need(earlier["events"]["acquisition_error"]==1)
    case = earlier["diagnostic"]
    need(case["exceptions"]==dict(outside=1) and case["reported"]==case["seen"]==17196)
    info = read("collection.json")
    flow = inventory.audit(HERE,info)
    need(flow==read("flow.json"))
    for row in flow["search"]:
        need(0<=row["date_ineligible"]<=row["reported"])
    print("Records outside the reporting interval",sum(p["date_ineligible"] for p in flow["search"]))
    return flow


def grid():
    requests = (HERE/"requests.jsonl").read_bytes().splitlines()
    return behavior.analyse(read("held.json")["calibration"],read("policies.json"),
                            list(map(json.loads,requests)))


def main():
    flow = samples()
    need(flow["capacity"]["advance"])
    program = "5992f9fc84dd72fc1dbdce3e6ac8f2104e76e8bc17b4d04f667a5b805dc781ba"
    study.assess(HERE,HERE,program)
    states = grid()
    need(states==read("behavior.json"))
    from drift import compare,probe
    rows = read("held.json")
    programs = read("policies.json")
    ledger = list(map(json.loads,(HERE/"requests.jsonl").read_bytes().splitlines()))
    pairs = compare(rows,programs,ledger,read("results.json")["results"])
    omissions = probe(rows,programs,ledger)
    need(pairs==read("paths.json") and omissions==read("omissions.json"))
    print("Matched all writer decisions, the pre-audit grid and post hoc diagnostics")
    print(sha(pack([flow,read("results.json"),read("corrections.json"),
                    read("attribution.json"),states,pairs,omissions])))


if __name__=="__main__":
    main()
