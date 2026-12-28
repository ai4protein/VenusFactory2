"""Run once on development. Reconstruct every prompt digest on replay."""
from pathlib import Path
import json
import sys
import traceback

from rounds import (HERE, LIB, ARMS, Stack, Program, controls, load, pack, sha, save,
                    need, waves, history)
from brief import FIELDS, prompt, decode

sys.path.insert(0,str(HERE.parent/"catalog-review"))
import adapter
sys.path.pop(0)


def signature(panel_pin):
    paths = [HERE/name for name in ("PROTOCOL.md","AMENDMENT.md","SAMPLING.md","rounds.py","brief.py",
                                    "evolve.py","release.py","oracle.py","assess.py",
                                    "diagnostics.py","contrast.py","title_models.py")]
    paths += [LIB/"agent/scientist/evidence_lab"/name for name in (
        "revision_calibration.py","offline_replay.py","return_policy.py")]
    paths += [HERE.parent/"catalog-review"/n for n in ("access.py","adapter.py")]
    paths += [HERE.parent/n for n in adapter.PINS]
    return sha(pack({p.name:sha(p.read_bytes()) for p in paths}|{"development":panel_pin}))


def run(panel,send,record):
    order = waves(panel)
    keys = [(line,arm) for line in range(3) for arm in ARMS]
    stacks = {k:Stack() for k in keys}
    paths = {k:dict(line=k[0],arm=k[1],programs=[stacks[k].current.export()],decisions=[])
             for k in keys}
    last = dict.fromkeys(keys)
    for g,indices in enumerate(order,1):
        wave = [panel[j] for j in indices]
        work = {}
        for key,stack in stacks.items():
            line,arm = key
            info,audit = history(stack,wave,arm,audit=True,last=last[key])
            message = prompt(stack,info)
            case = f"revision-{line}-{arm}-{g}"
            work[key] = case,message,FIELDS,lambda fields,s=stack:decode(s,fields)
            record(dict(case=case,request=sha(message.encode()),**audit))
        for turn in range(3):
            batch = [(line,ARMS[(line+g-1+turn)%3]) for line in range(3)]
            jobs = [work[key] for key in batch]
            receipts = send(jobs)
            need(len(receipts)==3)
            for key,job,row in zip(batch,jobs,receipts,strict=True):
                need(row["case"]==job[0] and row["request"]==sha(job[1].encode()))
                need(row["requested"]=="gpt-6.3-astra" and row["effort"]=="ultra")
                status,rule = row["status"],row["rule"]
                need(status in ("valid","invalid_expression","failed_delivery"))
                need((status=="valid")== (rule is not None))
                last[key] = (stacks[key],rule) if rule is not None else None
                if rule is not None:
                    need(rule["prediction"] in ("yield","adoption","refusal","reversal","regret"))
                    stacks[key] = stacks[key].revise(rule["move"],Program(rule["program"]))
                paths[key]["programs"].append(stacks[key].current.export())
                paths[key]["decisions"].append(dict(status=status,rule=rule))
    return dict(lines=list(paths.values()),controls=controls(panel,order))


OUTPUTS = ("requests.jsonl","attempts.jsonl","feedback.jsonl","programs.json")


def verify(panel_pin,lock):
    need(signature(panel_pin)==lock["method"])
    files = {k:(HERE/k).read_bytes() for k in OUTPUTS}
    need({k:sha(raw) for k,raw in files.items()}==lock["outputs"])
    rows = lambda name: list(map(json.loads,files[name].splitlines()))
    receipts,events,attempts = (rows(n) for n in OUTPUTS[:3])
    need(len(receipts)==len(events)==36 and len(attempts)==72)
    for group in range(12):
        for j in range(3):
            i = 3*group+j
            a,b = attempts[group*6+j],attempts[group*6+j+3]
            row = receipts[i]
            need(a["name"]==b["name"]==row["case"])
            need(a["event"]=="reserved" and b["event"]==row["status"])
            need(a["prompt_digest"]==row["request"] and b["digest"]==sha(adapter.wire(row)))
    observed,expected = iter(receipts),iter(events)
    def record(event):
        need(next(expected,None)==event)
    result = run(load("development",panel_pin),lambda jobs:[next(observed) for _ in jobs],record)
    need(next(observed,None) is None and next(expected,None) is None)
    need(pack(result)==files["programs.json"])
    return result


def dispatch(out, panel_pin, method):
    out = out.resolve()
    need(method==signature(panel_pin) and HERE.parents[2] not in (out,*out.parents))
    need(not out.exists() and not (HERE/"calibration.json").exists())
    panel = load("development",panel_pin)
    out.mkdir()
    (out/"private").mkdir()
    save(out/"reserved.json",dict(utc=adapter.now(),method=method,panel=panel_pin))
    try:
        meter = adapter.runtime()
        def record(event):
            with (out/"feedback.jsonl").open("ab") as f:
                f.write(adapter.wire(event))
        def send(jobs):
            need(signature(panel_pin)==method)
            return adapter.wave(meter,jobs,out/"requests.jsonl")
        result = run(panel,send,record)
        save(out/"programs.json",result)
        adapter.accounting(out/"requests.jsonl")
        need(signature(panel_pin)==method)
        lock = dict(utc=adapter.now(),method=method,panel=panel_pin,
                    outputs={k:sha((out/k).read_bytes()) for k in OUTPUTS})
        print("Lock",save(out/"frozen.lock",lock),flush=True)
    except BaseException as exc:
        info = dict(kind=type(exc).__name__,utc=adapter.now(),
                    lines=[x.lineno for x in traceback.extract_tb(exc.__traceback__)])
        save(out/"halted.json",info)
        print("Stopped",info,flush=True)
        raise SystemExit(1) from None


if __name__ == "__main__":
    need(len(sys.argv)==4)
    dispatch(Path(sys.argv[1]),sys.argv[2],sys.argv[3])
