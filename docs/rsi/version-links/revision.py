"""Develop decision updates using previously published offers. No new labels."""
from collections import Counter
from fractions import Fraction as Q
import json
import sys

import check_calibration
import correction
import credit
import delivery
import delivery_bank
import exposure
from reader import BASE, PRIVATE, digest, require, save, wire

STORE = PRIVATE/"policy-revisions"
BRANCH = ("carry","reset","reassign")
SEQUENCES = range(3)
ROUNDS = range(1,6)
ZERO = correction.parse(correction.START)
SOURCES = ("revision.py","REVISION.md","revision.txt","exposure.py","correction.py",
           "delivery_bank.py","delivery.py","reader.py","edits.py","credit.py",
           "calibrate.py","check_calibration.py","calibration.json","../supervisor/learning.py")


def name(p,k):
    return f"{p}-{k}"


def key(g,p,k):
    return f"r{g}-p{p}-"+("common" if g==1 else k)


def waves(g):
    if g==1:
        return [[(p,"carry") for p in SEQUENCES]]
    return [[(p,BRANCH[(p+offset+g)%3]) for p in SEQUENCES] for offset in range(3)]


def schedule():
    return [[key(g,p,k) for p,k in pairs] for g in ROUNDS for pairs in waves(g)]


def files():
    return {s:digest((BASE/s).read_bytes().replace(b"\r\n",b"\n")) for s in SOURCES}


def data():
    content = credit.LEDGER.read_bytes().replace(b"\r\n",b"\n")
    require(digest(content)==credit.OLD_HASH,"training ledger changed")
    lines = json.loads(content)["lines"]
    offers = {a:credit.load(a,lines) for a in credit.ARMS}
    require(all(x[0]==offers["inherit"][0] for x in offers.values()),"initial offers changed")
    return offers


class PathState:
    def __init__(self):
        self.history = {s:() for s in credit.ARMS}
        self.rule = ZERO
        self.summaries = []
        self.path = []

    def step(self, g, p, branch, offers):
        require(g==1+len(self.path),"wrong revision")
        groups, added = {}, []
        for source in (("common",) if g==1 else credit.ARMS):
            arm = "inherit" if g==1 else source
            _,feedback,records = exposure.wave(self.rule,self.history[arm],offers[arm][g-1],
                                              rotate=g>1 and branch=="reassign")
            groups[source] = records
            added.append(exposure.summary(g,source,feedback))
            for dst in (credit.ARMS if g==1 else (source,)):
                self.history[dst] += feedback
        self.summaries.extend(added)
        self.path.append(dict(slot=key(g,p,branch),groups=groups,summaries=added))

    def ask(self, p, branch):
        evidence = dict(sequence=p, revision=len(self.path), summaries=self.summaries,
                        starting_rule=ZERO if branch=="reset" else self.rule)
        return (BASE/"revision.txt").read_text(encoding="utf8")+wire(evidence).decode()

    def install(self, reply):
        tree = reply["program"]
        require((tree is None)==(reply["error"] is not None),"delivery mismatch")
        if tree is not None:
            require(wire(tree)==wire(correction.parse(wire(tree).decode())),"noncanonical")
            self.rule = tree
        self.path[-1]["installed"] = self.rule


def accounting(slots):
    totals = {}
    for field in delivery.COUNTERS:
        sample = [x[field] for x in slots.values() if x[field] is not None]
        totals[field] = dict(known=sum(sample),unknown=len(slots)-len(sample))
    return dict(calls=len(slots),errors=dict(Counter(x["error"] for x in slots.values() if x["error"])),
                totals=totals)


def run(offers, batch):
    states = {(p,k):PathState() for p in SEQUENCES for k in BRANCH}
    slots = {}
    for g in ROUNDS:
        for (p,k),state in states.items():
            state.step(g,p,k,offers)
        prompts = {}
        for (p,k),state in states.items():
            ask = state.ask(p,k)
            slot = key(g,p,k)
            require(prompts.setdefault(slot,ask)==ask,"divergent common prompts")
        for pairs in waves(g):
            questions = {key(g,p,k):prompts[key(g,p,k)] for p,k in pairs}
            result = batch(questions)
            require(result.keys()==questions.keys() and not slots.keys() & result.keys(),"out of order")
            for slot,row in result.items():
                require(digest(questions[slot])==row["prompt_sha256"],"wrong question")
            slots.update(result)
            if (any(delivery_bank.STOP.intersection(r["problems"]) for r in result.values()) or
                    all(r["error"] for r in result.values())):
                return dict(stopped=True,slots=slots,budget=accounting(slots))
        for (p,k),state in states.items():
            state.install(slots[key(g,p,k)])
    return dict(stopped=False,slots=slots,budget=accounting(slots),
                paths={name(p,k):s.path for (p,k),s in states.items()})


def registration():
    return dict(sources=files(),ledger=credit.OLD_HASH,waves=schedule(),requested=delivery.MODEL,
                effort=delivery.EFFORT,timeout=delivery_bank.TIMEOUT,characters=delivery.LIMIT)


def check_existing(folder):
    existing = {f.name for f in folder.iterdir()}
    expected = set()
    for group in schedule():
        wave = {k+".json" for k in group}
        if not existing & wave:
            break
        require(wave<=existing,"partial wave")
        expected.update(wave)
    require(expected==existing,"unexpected or interrupted files")


def main(live):
    check_calibration.verify_file(BASE/"calibration.json")
    offers = data()
    meta = registration()
    stamp = BASE/"revision_lock.json"
    if live:
        require(not any((BASE/f).exists() for f in ("revisions.json","revision_stop.json")),
                "closed study")
        require(stamp.exists() or not STORE.exists(),"prior unregistered store")
        save(stamp,meta)
        STORE.mkdir(exist_ok=True)
    require(stamp.is_file() and stamp.read_bytes().replace(b"\r\n",b"\n")==wire(meta)
            and STORE.is_dir() and not STORE.is_symlink(),"unbound study")
    check_existing(STORE)

    def batch(questions):
        require(registration()==meta,"changed study inputs")
        jobs = delivery_bank.run(STORE,questions,live,correction.parse)
        for k,r in jobs.items():
            print(k,r["error"],r["total_tokens"],r["seconds"],flush=True)
        return jobs

    out = run(offers,batch)
    require({p.name for p in STORE.iterdir()}=={s+".json" for s in out["slots"]}
            and registration()==meta,"extra slot or changed inputs")
    out["lock"] = digest(wire(meta))
    save(BASE/("revision_stop.json" if out["stopped"] else "revisions.json"),out)
    print(out["budget"],flush=True)
    require(not out["stopped"],"stop criterion reached")


if __name__=="__main__":
    require(sys.argv[1:] in ([],["--live"]),"unexpected arguments")
    main("--live" in sys.argv)
