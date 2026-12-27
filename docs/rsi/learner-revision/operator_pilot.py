"""Run the locked numerical writer comparison or reconstruct every public decision."""
from collections import Counter
import json
import sys

import operator_rules as core
import refit as f
from refit import require, mean
import requests_numeric as rx
from requests_numeric import wire,digest
from reader import save

ARMS = ("linked","masked","reassigned")
SEQS = range(3)
PATHS = tuple((p,k) for p in SEQS for k in ARMS)
HERE = f.HERE
LOCK = HERE/"operator_lock.json"
ARCHIVE = HERE.parents[3]/"operator-validation"/"receipts"
DONE = HERE/"operator.json"
STOPPED = HERE/"operator_stop.json"


def slot(g,p,k):
    return f"g{g}-s{p}-"+("common" if g==1 else k)


def waves(g):
    if g==1:
        return [[slot(g,p,ARMS[0]) for p in SEQS]]
    return [[slot(g,p,ARMS[(p+t+g)%3]) for p in SEQS] for t in SEQS]


def registration():
    files = ("writer.txt","OPERATOR.md","PROTOCOL.md","refits.json","operator_pilot.py",
             "requests_numeric.py","operator_rules.py","refit.py","../venue-editor/development.json",
             "../live-revision/gate.py","../live-revision/second_gate.py")
    files += tuple("../version-links/"+name+".py" for name in
                   ("delivery","delivery_bank","correction","exposure","edits","calibrate","reader"))
    return dict(sources={name:f.digest(f.read(HERE/name)) for name in files},
                model=rx.delivery.MODEL, effort=rx.delivery.EFFORT,
                seconds=rx.receipts.TIMEOUT, characters=rx.delivery.LIMIT,
                schedule=[w for g in range(1,6) for w in waves(g)])


def totals(slots):
    counters = {}
    for name in rx.delivery.COUNTERS:
        values = [r[name] for r in slots.values() if r[name] is not None]
        counters[name] = dict(known=sum(values),unknown=len(slots)-len(values))
    return dict(calls=len(slots),counters=counters,
                failures=dict(Counter(r["error"] for r in slots.values() if r["error"])),
                reconnects=sum(r["reconnections"] for r in slots.values()),
                https=sum(r["https_retry"] for r in slots.values()),
                unidentified=sum(r["actual_model"] is None for r in slots.values()))


class Sequence:
    def __init__(self,p,arm):
        self.p,self.arm = p,arm
        self.program = core.START
        self.history = ()
        self.previous = self.action = None
        self.log,self.reports = [],[]

    def prompt(self):
        info = dict(sequence=self.p, generation=len(self.log)+1, installed=self.program,
                    previous=self.previous, disposition=self.action, feedback=self.reports)
        return f.read(HERE/"writer.txt").decode()+wire(info).decode()

    def step(self,key,proposal,bank):
        incumbent = self.program
        item = dict(slot=key,incumbent=incumbent,offers=None,vote=None,
                    report_changed=None,action="F",installed=incumbent)
        self.previous = proposal
        self.action = "F"
        if proposal is not None:
            old = core.play(incumbent,bank)
            new = core.play(proposal,bank)
            contrast = core.comparison(old,new)
            result, = core.decide(incumbent,self.history,(contrast,))
            self.history += (result,)
            self.action = result.action
            if self.action=="A":
                self.program = proposal
            item.update(offers=list(map(str,contrast)),vote=core.gate.pack(result),
                        gain=str(result.gain),action=result.action,installed=self.program,
                        old=list(map(str,core.combined(old))),new=list(map(str,core.combined(new))),
                        candidate=new)
            if self.arm=="reassigned":
                altered = core.play(proposal,bank,True)
                item["report_changed"] = altered["report"]!=new["report"]
                item["mapping"] = {model:sum(t["offers"]!=a["offers"] for t,a in
                    zip(new["steps"][model],altered["steps"][model],strict=True))
                    for model in core.MODELS}
                self.reports.append(altered["report"])
            elif self.arm=="linked":
                self.reports.append(new["report"])
        self.log.append(item)


def run(batch):
    # No common diagnostic journal is passed to the writer or its judge.
    tasks = core.build(range(40))
    lines = {z:Sequence(*z) for z in PATHS}
    slots = {}
    def finish(stopped):
        return dict(stopped=stopped,slots=slots,budget=totals(slots),
                    paths={f"{p}-{k}":x.log for (p,k),x in lines.items()})
    for g in range(1,6):
        questions = {}
        for (p,k),line in lines.items():
            value = line.prompt()
            require(questions.setdefault(slot(g,p,k),value)==value, "initial prompt")
        for wave in waves(g):
            inquiry = {k:questions[k] for k in wave}
            records = batch(inquiry)
            require(records.keys()==inquiry.keys() and not records.keys() & slots.keys(), "wave")
            for name,row in records.items():
                require(row["prompt_sha256"]==digest(inquiry[name]),"prompt mismatch")
                if row["error"] is None:
                    require(row["program"] is not None and
                            rx.parse(wire(row["program"]).decode())==row["program"] and
                            row["formula_digest"]==digest(wire(row["program"])),"tree")
                else:
                    require(row["program"] is None,"failed submission")
            slots.update(records)
            if all(r["error"] for r in records.values()) or any(
                    rx.receipts.STOP.intersection(r["problems"]) for r in records.values()):
                return finish(True)
        current = {m:s[8*(g-1):8*g] for m,s in tasks.items()}
        for (p,k),line in lines.items():
            key = slot(g,p,k)
            line.step(key,slots[key]["program"],current)
    return finish(False)


def check_reservations(folder,meta):
    require(folder.is_dir() and not folder.is_symlink(),"receipt directory")
    remaining = {p.name for p in folder.iterdir()}
    for wave in meta["schedule"]:
        files = {k+".json" for k in wave}
        if not files & remaining:
            break
        require(files <= remaining,"incomplete reservation")
        remaining -= files
    require(not remaining,"pending or out of order")


def main(mode):
    meta = registration()
    require(json.loads(f.read(HERE/"refits.json"))["support"] is True,"opportunity check")
    if mode=="--register":
        require(all(not p.exists() and not p.is_symlink() for p in
                    (ARCHIVE,DONE,STOPPED,LOCK)),"already registered")
        save(LOCK,meta)
        return
    require(LOCK.is_file() and not LOCK.is_symlink() and f.read(LOCK)==wire(meta),"changed lock")
    live,replay = mode=="--live",mode=="--replay"
    if live:
        require(not any(p.exists() or p.is_symlink() for p in (DONE,STOPPED)), "closed study")
        ARCHIVE.mkdir(parents=True,exist_ok=True,mode=0o700)
    else:
        require(mode in ("--replay","--verify-private") and DONE.exists()!=STOPPED.exists(),
                "no terminal record")
        expected = f.read(DONE if DONE.exists() else STOPPED)
        stored = json.loads(expected)
    if not replay:
        check_reservations(ARCHIVE,meta)

    def batch(questions):
        require(registration()==meta, "changed files")
        if replay:
            return {k:stored["slots"][k] for k in questions}
        records = rx.run(ARCHIVE,questions,live)
        for k,r in records.items():
            print(k,r["error"],r["total_tokens"],r["seconds"],flush=True)
        return records

    result = run(batch)
    result["lock"] = digest(wire(meta))
    require(registration()==meta,"source drift")
    if not replay:
        require({p.name for p in ARCHIVE.iterdir()}=={s+".json" for s in result["slots"]},
                "incomplete archive")
    if live:
        save(STOPPED if result["stopped"] else DONE,result)
    else:
        require(wire(result)==expected,"changed report")
    print(result["stopped"],result["budget"],flush=True)
    return result


if __name__=="__main__":
    require(len(sys.argv)==2 and sys.argv[1] in ("--live","--replay","--register","--verify-private"),
            "mode")
    main(sys.argv[1])
