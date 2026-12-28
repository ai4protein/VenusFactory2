"""Frozen writer sequence, separate numerical replay and private transport."""
import json
from pathlib import Path
import sys
import traceback

import frame
from frame import HERE, need, pack, sha
from compare import ARMS, Program, DEFAULT, rows, elect
from brief import FIELDS, prompt, decode
import adapter


def pin():
    here = ("brief.py","writer.py","independent.py","compare.py","SPEC.md","scoring.py")
    src = HERE.parents[2]/"src"/"agent"/"scientist"/"evidence_lab"
    code = {k:sha((HERE/k).read_bytes()) for k in here}
    for name in ("offline_replay.py","return_policy.py"):
        code[name] = sha((src/name).read_bytes())
    code["adapter"] = sha((HERE.parent/"catalog-review"/"adapter.py").read_bytes())
    return sha(pack(dict(frame=frame.methods(),code=code)))


def sealed(path,digest):
    data = path.read_bytes()
    need(sha(data)==digest)
    return data


def save(path,object_):
    data = pack(object_)
    with path.open("xb") as f:
        f.write(data)
    return sha(data)


def opening(folder,split):
    seal = json.loads(sealed(folder/"split.lock",split))
    flow = json.loads(sealed(folder/"flow.json",seal["flow"]))
    need(flow["pin"]==frame.methods() and len(seal["release"])==4)
    plan = flow["plan"]
    need(plan["selected"]>=720 and 20<=plan["groups"]<=64)
    need(plan["capacity"] and plan["opportunity"]["advance"])
    def fetch(g,kind):
        return json.loads(sealed(folder/(kind+str(g)+".json"),seal["release"][g-1][kind]))
    # Reconcile aggregate writer-panel eligibility. No approval or test reads here.
    need(plan["opportunity"]==frame.gate([dict(train=fetch(g,"train")) for g in range(1,5)]))
    return seal,plan,fetch


def result(receipts,jobs):
    need(len(receipts)==len(jobs))
    out = []
    for record,(name,body,_,_) in zip(receipts,jobs,strict=True):
        need(record["case"]==name and record["request"]==sha(body.encode()))
        need(record["requested"]=="gpt-6.3-astra" and record["effort"]=="ultra")
        need(record["status"] in ("failed_delivery","invalid_expression","valid"))
        need((record["rule"] is None)==(record["status"]!="valid"))
        out.append(Program(record["rule"]) if record["rule"] is not None else None)
    return out


def run(fetch,send,record):
    jobs = [(f"start-{i}",prompt(),FIELDS,decode) for i in range(3)]
    initial = result(send(jobs),jobs)
    record("initial",valid=[p is not None for p in initial])
    stacks = {(i,k):(p or DEFAULT,) for i,p in enumerate(initial) for k in ARMS}
    paths = {key:dict(line=key[0],arm=key[1],start=stack[0].to_data(),updates=[])
             for key,stack in stacks.items()}
    for g in range(1,5):
        release = fetch(g,"train")
        train = rows(release,36)
        record("train",wave=g,digest=sha(pack(release)))
        incoming = {}
        for turn in range(3):
            keys = [(i,ARMS[(i+turn+g-1)%3]) for i in range(3)]
            jobs = [(f"round-{g}-{i}-{arm}",prompt(stacks[i,arm][-1],arm,train,g,i),
                     FIELDS,decode) for i,arm in keys]
            incoming.update(zip(keys,result(send(jobs),jobs),strict=True))
        need(set(incoming)==set(stacks))
        record("offers",wave=g,digest=sha(pack([[i,k,v.to_data() if v else None]
                                               for (i,k),v in incoming.items()])))
        panel = fetch(g,"approval")
        approval = rows(panel,24)
        record("approval",wave=g,digest=sha(pack(panel)))
        for key,p in incoming.items():
            updated,entry = elect(stacks[key],p,approval)
            paths[key]["updates"].append(entry)
            stacks[key] = updated
        record("votes",wave=g,digest=sha(pack(list(paths.values()))))
    return list(paths.values())


def reconstruct(fetch,receipts,events):
    items = iter(receipts)
    observed = []
    def record(event,**data):
        observed.append(dict(event=event,**data))
    def send(jobs):
        result = [next(items,None) for _ in jobs]
        need(None not in result)
        return result
    paths = run(fetch,send,record)
    need(observed==events and next(items,None) is None)
    return paths


def dispatch(source,dest,split,signature):
    path, out = Path(source).resolve(),Path(dest).resolve()
    need(signature==pin() and path!=out and not out.exists())
    need(HERE.parents[2] not in (out,*out.parents))
    _,_,fetch = opening(path,split)
    out.mkdir()
    (out/"private").mkdir()
    ledger = out/"requests.jsonl"
    save(out/"reserved.json",dict(methods=signature,split=split,utc=adapter.now()))
    def record(event,**data):
        with (out/"releases.jsonl").open("ab") as f:
            f.write(pack(dict(event=event,**data)))
        print("phase",event,data.get("wave",""),flush=True)
    try:
        meter = adapter.runtime()
        def send(jobs):
            need(pin()==signature)
            return adapter.wave(meter,jobs,ledger)
        outcomes = run(fetch,send,record)
        need(pin()==signature)
        count = adapter.accounting(ledger)
        signature = save(out/"programs.lock",dict(methods=signature,split=split,
            policies=save(out/"policies.json",outcomes),requests=count,
            attempts=sha((out/"attempts.jsonl").read_bytes()),
            releases=sha((out/"releases.jsonl").read_bytes()),utc=adapter.now()))
        print("Programs",signature,flush=True)
    except BaseException as error:
        info = dict(kind=type(error).__name__,
                    lines=[x.lineno for x in traceback.extract_tb(error.__traceback__)],
                    utc=adapter.now())
        save(out/"halted.json",info)
        print("Halt",info,flush=True)
        raise SystemExit(1) from None


if __name__=="__main__":
    dispatch(*sys.argv[1:])
