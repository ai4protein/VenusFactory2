"""Materialize numbered releases on demand. The test is never a training input."""
from pathlib import Path
import json
import sys
import traceback

import adapter
from access import ROOT, need, pack, sha
from sample import pin, TRAIN, REVIEW, SCORE, SUPPORT
from procedure import (ARMS, FIELDS, Rule, NEVER, REPO, Series, decode, examples, panel, prompt)


FILES = ("procedure.py","adapter.py","campaign.py","metrics.py","comparators.py","audit.py","readout.py")
ENGINE = REPO/"src"/"agent"/"scientist"/"evidence_lab"
MODULES = ("offline_replay.py","paired_review.py","calibrated_review.py")


def code():
    return dict(protocol=pin(), methods={x:sha((ROOT/x).read_bytes()) for x in FILES},
                engine={x:sha((ENGINE/x).read_bytes()) for x in MODULES})


def sealed(path, key):
    raw = path.read_bytes()
    need(sha(raw)==key)
    return json.loads(raw)


def write(path, item):
    data = pack(item)
    with path.open("xb") as stream:
        stream.write(data)
    return sha(data)


def validate(block, year, count):
    need(set(block) == {"year","rows","groups","calibration"} and block["year"] == year)
    need(len(block["rows"]) == len(block["groups"]) == count)
    need(len(block["calibration"]) == SUPPORT)
    for i, root in enumerate(block["groups"]):
        need(type(root) is int and 0<=root<=i and block["groups"][root]==root)
    panel(block)
    return block


def source(path, split):
    control = sealed(path/"split.lock",split)
    need(control["protocol"] == pin() and len(control["development"]) == 6)
    meta = sealed(path/"flow.json",control["flow"])
    need(meta["protocol"] == pin() and meta["capacity"]["advance"])
    need(all(b["usable"] for b in meta["panels"]))
    def release(index):
        need(type(index) is int and 0<=index<6)
        block = sealed(path/f"release{index}.json",control["development"][index])
        year = (TRAIN, REVIEW)[index%2][index//2]
        return validate(block,year,SCORE)
    return release


def result(replies, jobs):
    need(len(replies)==len(jobs))
    candidates = {}
    for row, (name, text, _, _) in zip(replies,jobs,strict=True):
        need(row["case"]==name and row["request"]==sha(text.encode()))
        need(row["status"] in {"valid","failed_delivery","invalid_expression"})
        valid = row["status"]=="valid"
        need(valid == (row["rule"] is not None))
        candidates[name] = Rule(row["rule"]) if valid else None
    return candidates


def run(release, dispatch, note):
    jobs = [(f"writer-{i}-g0",prompt(),FIELDS,decode) for i in range(3)]
    initial = result(dispatch(jobs),jobs)
    series, valid = {}, []
    for i in range(3):
        first = initial[f"writer-{i}-g0"]
        if first is not None:
            valid.append(i)
        for arm in ARMS:
            series[i,arm] = Series(first or NEVER)
    note("initial",valid=valid)
    for j in range(3):
        train = release(2*j)
        inputs = panel(train)
        note("training",index=j,year=inputs.period,digest=sha(pack(train)))
        incoming = {}
        for turn in range(3):
            jobs = []
            labels = {}
            for i in range(3):
                arm = ARMS[(i+j+turn)%3]
                parent = series[i,arm].active
                if i not in valid:
                    incoming[i,arm] = None
                    continue
                feedback = None if arm=="unaided" else examples(parent,train,arm=="reassigned")
                name = f"writer-{i}-g{j+1}-{arm}"
                labels[name] = (i,arm)
                jobs.append((name,prompt(parent,feedback),FIELDS,decode))
            if jobs:
                returned = result(dispatch(jobs),jobs)
                for name, key in labels.items():
                    incoming[key] = returned[name]
        need(set(incoming) == set(series))
        offers = {k:v.submit(incoming[k] or v.active,inputs) for k,v in series.items()}
        need(all(len(v.parent.reviews)==j for v in offers.values()))
        encoded = [[i,arm,x.rule.to_data(),incoming[i,arm] is not None] for (i,arm),x in offers.items()]
        note("offers",index=j,digest=sha(pack(encoded)))
        # Only now is the subsequent review release made available.
        data = release(2*j+1)
        check = panel(data)
        note("review",index=j,year=check.period,digest=sha(pack(data)))
        updated = {k:v.resolve(check) for k,v in offers.items()}
        for k,v in updated.items():
            if k[0] not in valid:
                need(v.active==NEVER)
        series = updated
        note("decisions", index=j, actions=[v.receipts[-1].decision for v in series.values()])
    return series


def projection(series):
    def decision(event):
        return dict(submitted=event.submitted.to_data(), active=event.approved.to_data(),
                    decision=event.decision, reversal_checked=event.reversal is not None,
                    considered=event.challenge is not None)
    return [dict(line=i,arm=arm,updates=list(map(decision,v.receipts))) for (i,arm),v in series.items()]


def reconstruct(blocks, records, events):
    """Replay every prompt digest and the release order without contacting a provider."""
    remaining = list(records)
    released = iter(blocks)
    checks = []
    def call(jobs):
        part = remaining[:len(jobs)]
        del remaining[:len(jobs)]
        return part
    def unlock(i):
        need(i==sum(n["event"] in ("training","review") for n in checks))
        return next(released)
    def note(event,**data):
        checks.append(dict(event=event,**data))
    series = run(unlock,call,note)
    need(not remaining and checks==events and next(released,None) is None)
    return series


def main(data, destination, split, methods):
    path, out = Path(data).resolve(), Path(destination).resolve()
    need(sha(pack(code()))==methods and path!=out and REPO not in out.parents)
    acquire = source(path,split)
    need(not out.exists())
    out.mkdir()
    (out/"private").mkdir()
    ledger = out/"requests.jsonl"
    def note(event,**data):
        with (out/"releases.jsonl").open("ab") as f:
            f.write(pack(dict(event=event,**data)))
        print("phase",event,data.get("index",""),flush=True)
    write(out/"reserved.json",dict(methods=methods,split=split,utc=adapter.now()))
    try:
        meter = adapter.runtime()
        def dispatch(jobs):
            need(sha(pack(code()))==methods)
            return adapter.wave(meter,jobs,ledger)
        series = run(acquire,dispatch,note)
        need(sha(pack(code()))==methods)
        logged = adapter.accounting(ledger)
        paths = write(out/"policies.json",projection(series))
        signature = write(out/"programs.lock",dict(methods=methods,split=split,policies=paths,
            requests=logged, releases=sha((out/"releases.jsonl").read_bytes()),
            attempts=sha((out/"attempts.jsonl").read_bytes()), utc=adapter.now()))
        print("locked",signature,flush=True)
    except BaseException as exc:
        write(out/"halted.json",dict(error=type(exc).__name__,utc=adapter.now()))
        raise


if __name__=="__main__":
    try:
        main(*sys.argv[1:])
    except BaseException as exc:
        print(type(exc).__name__,[f.lineno for f in traceback.extract_tb(exc.__traceback__)],flush=True)
        raise SystemExit(1) from None
