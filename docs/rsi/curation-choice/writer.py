"""One submission per revision. Authenticate data, prompts and decisions."""
import json
from pathlib import Path
import sys
import traceback

from corpus import HERE, need, pack, sha, save, log, value
from episodes import Gate, RAW, assess, methods, pairs
from brief import ARMS, FIELDS, prompt, decode, shown

sys.path.insert(1,str(HERE.parent/"catalog-review"))
import adapter


def pin():
    code = {k:sha((HERE/k).read_bytes()) for k in ("brief.py","writer.py","SPEC.md")}
    for k in ("adapter.py","access.py"):
        code[k] = sha((HERE.parent/"catalog-review"/k).read_bytes())
    return sha(pack(dict(episodes=methods(),code=code)))


def sealed(path,digest):
    data = path.read_bytes()
    need(sha(data)==digest)
    return data


def opening(folder,split):
    seal = json.loads(sealed(folder/"development.lock",split))
    report = json.loads(sealed(folder/"screen.json",seal["screen"]))
    data = json.loads(sealed(folder/"development.json",seal["panel"]))
    receipts = list(map(json.loads,sealed(folder/"download.jsonl",seal["receipts"]).splitlines()))
    files = value(HERE/"sources.json")["files"]
    train = [k for k in files if k not in ("la_test","li_test")]
    need(len(receipts)==2*len(train))
    for i,k in enumerate(train):
        start,end = receipts[2*i:2*i+2]
        need(start==dict(key=k,state="requested") and end["key"]==k and end["state"]=="received")
        need(end["digest"]==files[k]["sha256"] and 0<end["size"]<=12000000)
    need(report["methods"]==methods() and report["flow"]["source"]==sha((HERE/"sources.json").read_bytes()))
    need(report["passed"] and report["flow"]["census"]["capacity"])
    opportunity = assess(data)
    need(report["opportunity"]==opportunity and opportunity["passed"])
    return report,data


def result(receipts,jobs):
    need(len(receipts)==len(jobs))
    out = []
    for record,(name,body,_,_) in zip(receipts,jobs,strict=True):
        need(record["case"]==name and record["request"]==sha(body.encode()))
        need(record["requested"]=="gpt-6.3-astra" and record["effort"]=="ultra")
        need(record["status"] in ("failed_delivery","invalid_expression","valid"))
        need((record["rule"] is None)==(record["status"]!="valid"))
        out.append(Gate(record["rule"]) if record["rule"] is not None else None)
    return out


def run(data,send,record):
    jobs = [(f"start-{i}",prompt(),FIELDS,decode) for i in range(3)]
    initial = result(send(jobs),jobs)
    record("initial",valid=[p is not None for p in initial])
    parents = {(i,k):p or Gate(RAW) for i,p in enumerate(initial) for k in ARMS}
    memory = {key:[] for key in parents}
    paths = {key:dict(line=key[0],arm=key[1],rules=[v.to_data()],invalid=[initial[key[0]] is None])
             for key,v in parents.items()}
    for g,groups in enumerate(data,1):
        train = pairs(groups)
        record("release",wave=g,digest=sha(pack(train)))
        incoming = {}
        for turn in range(3):
            keys = [(i,ARMS[(i+turn+g-1)%3]) for i in range(3)]
            jobs = []
            for i,arm in keys:
                release = shown(train,arm,g,i)
                body = prompt(parents[i,arm],memory[i,arm],release)
                jobs.append((f"round-{g}-{i}-{arm}",body,FIELDS,decode))
                memory[i,arm].extend(release)
            incoming.update(zip(keys,result(send(jobs),jobs),strict=True))
        need(set(incoming)==set(parents))
        for key,p in incoming.items():
            if p is not None:
                parents[key] = p
            paths[key]["rules"].append(parents[key].to_data())
            paths[key]["invalid"].append(p is None)
        record("revisions",wave=g,digest=sha(pack(list(paths.values()))))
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
    _,fetch = opening(path,split)
    out.mkdir()
    (out/"private").mkdir()
    ledger = out/"requests.jsonl"
    save(out/"reserved.json",dict(methods=signature,split=split,utc=adapter.now()))
    def record(event,**data):
        with (out/"releases.jsonl").open("ab") as f:
            f.write(adapter.wire(dict(event=event,**data)))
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
