"""Numerical replay. The only evaluation entry point first reconstructs all approvals."""
import json
import sys

import writer
import accounting
from compare import shuffle, rows
from frame import HERE, need, pack, sha
from scoring import evaluate


def lines(folder,name,digest):
    raw = writer.sealed(folder/(name+".jsonl"),digest)
    parsed = list(map(json.loads,raw.splitlines()))
    need(raw==b"".join(map(pack,parsed)))
    return parsed


def displacement(data):
    report = []
    for g,wave in enumerate(data,1):
        truth = rows(wave["train"],36)
        pairs = []
        for i in range(3):
            moved = shuffle(truth,260520+10*g+i)
            need([r[:3] for r in truth]==[r[:3] for r in moved])
            need(sorted((x,z) for x,_,_,z in truth)==sorted((x,z) for x,_,_,z in moved))
            pairs.append(sum(a!=b for a,b in zip(truth,moved,strict=True)))
        report.append(pairs)
    return report


def authenticate(path,signature):
    lock = json.loads(writer.sealed(path/"programs.lock",signature))
    need(lock["methods"]==writer.pin())
    seal,plan,fetch = writer.opening(path,lock["split"])
    audit = json.loads((path/"collection.json").read_bytes())
    flow = json.loads(writer.sealed(path/"flow.json",seal["flow"]))
    accounting.check_collection(flow,audit)
    need(audit["checkpoints"][-1]["seal"]==lock["split"])
    calls = lines(path,"requests",lock["requests"])
    attempts = lines(path,"attempts",lock["attempts"])
    events = lines(path,"releases",lock["releases"])
    totals = accounting.usage(calls,attempts)
    policies = writer.reconstruct(fetch,calls,events)
    need(pack(policies)==writer.sealed(path/"policies.json",lock["policies"]))
    development = [{k:fetch(g,k) for k in ("train","approval")} for g in range(1,5)]
    diagnostics = accounting.diagnostics(development,flow)
    log = dict(usage=totals,eligibility=diagnostics,changed=displacement(development))
    return policies,plan,development,seal,log


def conclusion(answers,valid):
    primary = all(v["results"]["recent"]["passed"] for v in answers.values())
    joint = all(v["results"]["own"]["passed"] for v in answers.values())
    return primary and joint and valid==39


def score(path,signature):
    policies,plan,dev,seal,metrics = authenticate(path,signature)
    test = json.loads(writer.sealed(path/"held.json",seal["held"]))
    print("Reconstructed approvals. Evaluating both endpoints.",flush=True)
    answers = evaluate(policies,test,plan["groups"])
    all_calls = metrics["usage"]["all"]
    valid = all_calls["valid"]
    result = dict(signature=signature,answers=answers,valid=valid,requests=all_calls["requests"],
                  usage=all_calls["usage"],passed=conclusion(answers,valid))
    return result, metrics, policies, dev, test


def verify(path,signature,publish=False):
    from check_curves import check_curves
    from check_stack import check_stack
    result,metrics,programs,development,held = score(path,signature)
    print("Checking paired curves and every approval.",flush=True)
    need(check_curves(programs,held,result["answers"]))
    review = check_stack(development,programs,held,result["answers"])
    need(set(review)==set(held))
    items = dict(results=result,metrics=metrics,alternatives=review)
    digests = {}
    for k,item in items.items():
        filename = path/(k+".json")
        if publish:
            writer.save(filename,item)
        need(pack(item)==filename.read_bytes())
        digests[k] = sha(pack(item))
    print("Verified",digests,flush=True)
    return sha(pack(digests))


if __name__=="__main__":
    if len(sys.argv)==3 and sys.argv[1]=="--publish":
        print(verify(HERE,sys.argv[2],True))
    else:
        need(len(sys.argv)==1)
        frozen = json.loads((HERE/"replay.lock").read_bytes())
        digest = verify(HERE,frozen["signature"])
        need(digest==frozen["verified"])
        print(digest)
