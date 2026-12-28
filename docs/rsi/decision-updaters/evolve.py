"""A reserved decision cannot be replaced. Replay uses public numerical outputs only."""
import json
from pathlib import Path
import sys
import traceback
import provenance

from author import FIELDS, Stack, decode, prompt
from panels import ARMS, HERE, LIB, PUBLIC, feedback, load, need, pack, paired, save, sha
from screen import inspect

sys.path.insert(0,str(PUBLIC/"catalog-review"))
import adapter
sys.path.pop(0)


OUTPUTS = ("requests.jsonl","attempts.jsonl","feedback.jsonl","programs.json")


def signature(pin):
    path = LIB/"agent/scientist/evidence_lab"
    paths = [path/name for name in ("decision_updater.py","offline_replay.py","return_policy.py")]
    paths += [HERE/name for name in (
        "design.md","sampling.md","identifiers.md","recovery.md","recover.py","multiple.py","intake.py","authorship.md","clarifications.md","author.py","evolve.py","project_panel.py","check_forecast.py",
        "oracle.py","check_ridge.py","verify_screen.py","panels.py","screen.py","assess.py")]
    paths += [PUBLIC/"revision-calibration/title_models.py",PUBLIC/"program-audits/collect.py",
              HERE/"filtered.py",HERE/"provenance.py",HERE/"changes.md",HERE/"account_changes.py",
              HERE/"history-size.md",HERE/"learning.py"]
    paths += [PUBLIC/"catalog-review"/n for n in ("access.py","adapter.py")]
    paths += [PUBLIC/n for n in adapter.PINS]
    return sha(pack({p.relative_to(HERE.parents[2]).as_posix():sha(p.read_bytes()) for p in paths}
                    |{"development":pin}))


def qualify(pin):
    panel = load(pin)
    status = inspect(panel)
    need(status["advance"] and pack(status)==(HERE/"support.json").read_bytes())
    return panel


def run(panel,send,record):
    keys = [(line,arm) for line in range(3) for arm in ARMS]
    stacks = {key:Stack() for key in keys}
    last = dict.fromkeys(keys)
    paths = {key:dict(line=key[0],arm=key[1],active=[stacks[key].current.export()],events=[])
             for key in keys}
    for g,wave in enumerate(paired(panel),1):
        jobs = {}
        for key,stack in stacks.items():
            line,arm = key
            prior = last[key]
            choices = None if prior is None else prior[0].options(prior[1])
            decision = None if prior is None else {k:prior[1][k] for k in ("move","prediction")}
            info = feedback(stack.current,wave,arm,previous=choices)
            message = prompt(stack,info,decision)
            name = f"updater-{line}-{arm}-{g}"
            jobs[key] = name,message,FIELDS,lambda row,s=stack:decode(s,row)
            record(dict(case=name,request=sha(message.encode()),display=sha(pack(info))))
        for turn in range(3):
            batch = [(line,ARMS[(line+g-1+turn)%3]) for line in range(3)]
            receipts = send([jobs[key] for key in batch])
            need(len(receipts)==3)
            for key,row in zip(batch,receipts,strict=True):
                name,message = jobs[key][:2]
                need(row["case"]==name and row["request"]==sha(message.encode()))
                need(row["requested"]=="gpt-6.3-astra" and row["effort"]=="ultra")
                status,rule = row["status"],row["rule"]
                need(status in ("valid","invalid_expression","failed_delivery"))
                need((status=="valid")== (rule is not None))
                last[key] = None if rule is None else (stacks[key],rule)
                if rule is not None:
                    stacks[key] = stacks[key].revise(rule)
                paths[key]["active"].append(stacks[key].current.export())
                paths[key]["events"].append(dict(status=status,rule=rule))
    return dict(lines=list(paths.values()))


def verify(pin,lock):
    need(lock["panel"]==pin and signature(pin)==lock["method"])
    files = {k:(HERE/k).read_bytes() for k in OUTPUTS}
    need({k:sha(v) for k,v in files.items()}==lock["outputs"])
    receipts,attempts,events = [list(map(json.loads,files[name].splitlines())) for name in OUTPUTS[:3]]
    need(len(receipts)==len(events)==36 and len(attempts)==72)
    for group in range(12):
        for j in range(3):
            row = receipts[group*3+j]
            start,end = attempts[group*6+j],attempts[group*6+j+3]
            provenance.check(row["usage"],row["total_source"])
            need(start["name"]==end["name"]==row["case"])
            need(start["event"]=="reserved" and end["event"]==row["status"])
            need(start["prompt_digest"]==row["request"] and end["digest"]==sha(adapter.wire(row)))
    observed,expected = iter(receipts),iter(events)
    def record(event):
        need(next(expected,None)==event)
    result = run(qualify(pin),lambda jobs:[next(observed) for _ in jobs],record)
    need(next(observed,None) is None and next(expected,None) is None)
    need(pack(result)==files["programs.json"])
    return result


def dispatch(out,pin,method):
    canonical = HERE.parents[3]/"decision-updater-authors"
    need(out.resolve()==canonical and not canonical.is_symlink())
    out = canonical
    need(method==signature(pin) and HERE.parents[2] not in (out,*out.parents))
    need(not out.exists() and not (HERE/"programs.json").exists())
    panel = qualify(pin)
    out.mkdir()
    (out/"private").mkdir()
    save(out/"reserved.json",dict(utc=adapter.now(),method=method,panel=pin))
    try:
        meter = adapter.runtime()
        def record(event):
            with (out/"feedback.jsonl").open("ab") as f:
                f.write(adapter.wire(event))
        def send(jobs):
            need(signature(pin)==method)
            return adapter.wave(meter,jobs,out/"requests.jsonl")
        with provenance.annotate(adapter,meter):
            results = run(panel,send,record)
        save(out/"programs.json",results)
        adapter.accounting(out/"requests.jsonl")
        need(signature(pin)==method)
        lock = dict(utc=adapter.now(),method=method,panel=pin,
                    outputs={k:sha((out/k).read_bytes()) for k in OUTPUTS})
        print("Lock",save(out/"frozen.lock",lock),flush=True)
    except BaseException as exc:
        info = dict(kind=type(exc).__name__,utc=adapter.now(),
                    lines=[x.lineno for x in traceback.extract_tb(exc.__traceback__)])
        save(out/"halted.json",info)
        print("Stopped",info,flush=True)
        raise SystemExit(1) from None


if __name__=="__main__":
    need(len(sys.argv)==4)
    dispatch(Path(sys.argv[1]),sys.argv[2],sys.argv[3])
