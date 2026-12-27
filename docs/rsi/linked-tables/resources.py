"""Condense attempt counts and failures without persisting request addresses."""
from collections import Counter
import json
from pathlib import Path

from source import ROOT, need, pack, sha
from campaign import request_counts
from attrition import subset


def summary(rows):
    totals = request_counts(rows)
    attempts = Counter()
    errors = []
    for row in rows:
        if row["event"] == "start":
            attempts[row["label"]] += 1
            need(attempts[row["label"]] == row["attempt"] <= 3)
        if row["event"] == "failed":
            errors.append(dict(code=row["code"], kind=row["kind"], attempt=row["attempt"],
                               position=row["label"]))
    return dict(totals, planned=len(attempts), failed_attempts=errors)


def ledger(folder):
    main = list(map(json.loads, (ROOT/"events.jsonl").read_bytes().splitlines()))
    check = list(map(json.loads, (folder/"events.jsonl").read_bytes().splitlines()))
    probe = list(map(json.loads, (ROOT/"discovery.jsonl").read_bytes().splitlines()))
    need(Counter(row["event"] for row in probe) == {"request":3, "received":3})
    need(main[-1]["event"] == "sealed")
    need(main[-1]["digest"] == sha((ROOT/"observations.json").read_bytes()))
    need(json.loads((folder/"subset.json").read_bytes()) == json.loads(pack(subset(main))))
    first = next(i for i,x in enumerate(main) if x["event"] == "frame_error")
    new = next(i for i,x in enumerate(main) if str(x.get("label","")).startswith("frame220"))
    start = next(i for i,x in enumerate(main) if x["event"] == "reserved")
    need(main[first]["kind"] == "KeyError")
    need(main[start-1]["event"] == "frame")
    sources = {k:sha((ROOT/k).read_bytes()) for k in main[start]["sources"]}
    need(main[start]["sources"] == sources)
    need(main[start-1]["summary"] == json.loads((ROOT/"observations.json").read_bytes())["roster"])
    losses = json.loads((folder/"losses.json").read_bytes())
    need(losses["events"] == request_counts(check)["events"])
    phases = dict(first_frame=summary(main[:first]), inspection=summary(main[first+1:new]),
                  frame=summary(main[new:start]), primary=summary(main[start:]), loss_audit=summary(check))
    return dict(probe=3, first_frame_failure=main[first]["kind"], phases=phases,
                reservations=dict(primary=main[start]["utc"], sealed=main[-1]["utc"],
                                  audit=check[0]["utc"]), model_calls=0, tokens=0)


if __name__ == "__main__":
    import sys
    audit = Path(sys.argv[1])
    record = ledger(audit)
    with (ROOT/"resources.json").open("xb") as stream:
        stream.write(pack(record))
    print({n:v["events"] for n,v in record["phases"].items()})
