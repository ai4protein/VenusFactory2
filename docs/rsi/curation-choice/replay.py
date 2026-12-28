"""Offline replay and explicit source rebuilding for the curation study."""
import json
from pathlib import Path
import sys

from corpus import HERE, need, pack, sha, save, value, acquire, project
from writer import opening, reconstruct, sealed, pin
from episodes import pairs
from actions import decisions, stacks
from totals import evaluate
from transitions import secondary
from isolation import isolation
from meter import usage
from verify_corpus import check


def authenticate(root, signature):
    seal = json.loads(sealed(root/"programs.lock",signature))
    need(seal["methods"]==pin())
    report,dev = opening(root,seal["split"])
    def rows(k):
        data = sealed(root/(k+".jsonl"),seal[k])
        return list(map(json.loads,data.splitlines()))
    req = rows("requests")
    balance = usage(req,rows("attempts"))
    programs = reconstruct(dev,req,rows("releases"))
    need(pack(programs)==sealed(root/"policies.json",seal["policies"]))
    stacks(programs)
    return report,dev,programs,balance


def extract(root,signature,dest):
    """Fetch public text in memory after locking the programs and check twice."""
    report,dev,_,_ = authenticate(root,signature)
    dest.mkdir()
    sources = acquire(dest,include_test=True)
    flow,panels,test = project(sources)
    need(pack(panels)==pack(dev) and pack(flow)==pack(report["flow"]))
    need(check(sources,flow,panels,test))
    print("Two independent projections agree on all training and evaluation inputs.")
    held = save(dest/"held.json",test)
    evidence = dict(programs=signature,held=held,receipts=sha((dest/"download.jsonl").read_bytes()))
    print(save(dest/"test.lock",evidence))


def verify_data(test,report):
    need(set(test)=={"act","ias"})
    flow = report["flow"]
    for name,groups in test.items():
        maximum = 3 if name=="act" else 1
        need(len(groups)==flow["census"][name] and len(groups)>=40)
        need(all(1<=len(v)<=maximum for v in groups))
        need(len(pairs(groups))==flow["census"][name+"_episodes"])
        forecasts = [[[row[:3] for row in episode] for episode in group] for group in groups]
        need(sha(pack(forecasts))==flow["forecasts"][name])


def opening_test(root,signature,lock):
    report,dev,programs,balance = authenticate(root,signature)
    proof = json.loads(sealed(root/"test.lock",lock))
    need(proof["programs"]==signature)
    official = value(root/"sources.json")["files"]
    events = list(map(json.loads,sealed(root/"test_download.jsonl",proof["receipts"]).splitlines()))
    need(len(events)==2*len(official))
    for i,(key,info) in enumerate(official.items()):
        start,end = events[2*i:2*i+2]
        need(start==dict(key=key,state="requested") and end["key"]==key and end["state"]=="received")
        need(end["digest"]==info["sha256"] and 0<end["size"]<=12000000)
    test = json.loads(sealed(root/"held.json",proof["held"]))
    verify_data(test,report)
    return programs,dev,test,balance


def conclusion(balance,answers):
    need(set(answers)=={"act","ias"})
    row = balance["all"]
    complete = (row["requests"]==row["valid"]==39 and not any(row["missing_usage"].values()))
    return complete and all(x["passed"] for x in answers.values())


def score(root,signature,lock):
    programs,dev,test,balance = opening_test(root,signature,lock)
    selected,answers,details = {},{},{}
    for name,groups in test.items():
        print("Computing decisions",name,flush=True)
        screens = [s for s,_ in pairs(groups)]
        selected[name] = decisions(programs,dev,screens)
        print("Auditing frozen actions",name,flush=True)
        answers[name] = evaluate(name,groups,selected[name])
        details[name] = secondary(groups,dev,programs,selected[name],answers[name])
        details[name]['history'] = isolation(groups,dev,programs,selected[name])
    return selected,details,dict(answers=answers,usage=balance,signature=signature,
                         lock=lock,passed=conclusion(balance,answers))


def replay(root,signature,lock,publish=False):
    actions,details,results = score(root,signature,lock)
    digests = dict(programs=signature,test=lock)
    for name,item in (("actions",actions),("diagnostics",details),("results",results)):
        path = root/(name+".json")
        if publish:
            save(path,item)
        data = path.read_bytes()
        need(pack(item)==data)
        digests[name] = sha(data)
    if publish:
        save(root/"replay.lock",digests)
    need((root/"replay.lock").read_bytes()==pack(digests))
    print("Verified",digests,flush=True)
    return sha(pack(digests))


if __name__=="__main__":
    if len(sys.argv)==4 and sys.argv[1]=="--sources":
        extract(HERE,sys.argv[2],Path(sys.argv[3]))
    elif len(sys.argv)==4 and sys.argv[1]=="--publish":
        print(replay(HERE,*sys.argv[2:],True))
    else:
        need(len(sys.argv)==1)
        evidence = value(HERE/"replay.lock")
        print(replay(HERE,evidence["programs"],evidence["test"]))
