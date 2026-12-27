"""Evaluate only after all proposals, reviews, measurements and source files are sealed."""
from pathlib import Path
import json
import sys
import traceback

import audit
import campaign as run
import metrics
import pilot
import sample
from access import ROOT, need, pack, sha
from procedure import NEVER, Rule


def lines(path, digest):
    raw = path.read_bytes()
    need(sha(raw)==digest)
    rows = [json.loads(line) for line in raw.splitlines()]
    need(b"".join(map(pack,rows))==raw)
    return rows


def replay(data, delivered, pin):
    lock = run.sealed(delivered/"programs.lock",pin)
    need(lock["methods"]==sha(pack(run.code())))
    control = run.sealed(data/"split.lock",lock["split"])
    inventory = run.sealed(data/"flow.json",control["flow"])
    earlier = run.sealed(data/"pilot.json",inventory["pilot"])
    need(earlier["results"]==pilot.support(earlier["rows"],earlier["groups"]))
    need(earlier["lock"]==pilot.pin() and earlier["results"]["advance"])
    requests = lines(delivered/"requests.jsonl",lock["requests"])
    attempts = lines(delivered/"attempts.jsonl",lock["attempts"])
    receipts = lines(delivered/"releases.jsonl",lock["releases"])
    policies = run.sealed(delivered/"policies.json",lock["policies"])
    usage = audit.metering(requests,attempts)
    release = run.source(data,lock["split"])
    development = [release(i) for i in range(6)]
    series = run.reconstruct(development,requests,receipts)
    need(run.projection(series)==policies)
    first = [Rule(r["rule"]) if r["rule"] else NEVER for r in requests[:3]]
    valid = [i for i,r in enumerate(requests[:3]) if r["status"]=="valid"]
    need(usage["requests"]==3+9*len(valid))

    # No scoring data from the last year are opened before all checks above.
    test = run.sealed(data/"held.json", control["held"])
    n = inventory["panels"][-1]["score"]
    need(80<=n<=120)
    run.validate(test,sample.TEST,n)
    need(len(set(test["groups"]))>=60)
    blocks = development+[test]
    for meta,d in zip(inventory["panels"],blocks,strict=True):
        need(meta["year"]==d["year"] and meta["score"]==len(d["rows"]))
        need(meta["components"]==len(set(d["groups"])))
        need(meta["largest"]==max(d["groups"].count(c) for c in set(d["groups"])))
        need(meta["largest"]*5<=meta["score"])
    need(inventory["capacity"]==sample.capacity(blocks,inventory["panels"]))
    analysis = metrics.analyse(series,first,test,earlier["rows"],valid)
    need(audit.verify_votes(series,first,test,analysis))
    return dict(programs=pin, resources=usage, results=analysis)


def main(args):
    if not args:
        final = json.loads((ROOT/"results.json").read_bytes())
        need(pack(final)==(ROOT/"results.json").read_bytes())
        need(final==replay(ROOT,ROOT,final["programs"]))
        print(sha(pack(final)))
        return
    data, delivery, digest = args
    folder = Path(delivery)
    need(not (folder/"results.json").exists())
    output = replay(Path(data),folder,digest)
    result = run.write(folder/"results.json",output)
    print(result,output["resources"],output["results"]["intervals"],flush=True)


if __name__=="__main__":
    try:
        main(sys.argv[1:])
    except BaseException as exc:
        print(type(exc).__name__,[v.lineno for v in traceback.extract_tb(exc.__traceback__)],flush=True)
        raise SystemExit(1) from None
