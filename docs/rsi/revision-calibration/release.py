"""Produce one anonymous release at a time. No evaluation mode exists."""

from pathlib import Path
import json
import sys
import traceback

from assign import HOME, checked, digest, log, need, pack, read_part, restore, save
from gather import vectors
from title_models import fit

SIZES = {"development":(63,376), "calibration":(61,534)}
SELECTION = "e8fdabc9556e11f8a784c708a016f3d851c5eca83f32a59f58cb6d854dcb8ed3"
POOLS = "c31003fcec77f90c5dcf3f48f0b11b06482cf34317966df69bde2a2bc0698579"


def labels(raw,index,rows,selected,part):
    column,answers = read_part(raw,index,rows,selected,part)
    need(column == "Level 0 Category" and set(answers.values()) == {"Curatable","Uncuratable"})
    return {i:int(v=="Curatable") for i,v in answers.items()}


def rank(tasks,features,model):
    return [[[model.rank([features[i] for i in pool]) for pool in episode]
             for episode in journal] for journal in tasks]


def join(tasks,ranked,truth):
    def combine(block,order):
        return [[r,[truth[i] for i in p]] for p,r in zip(block,order,strict=True)]
    return [[combine(block,order) for block,order in zip(journal,ranks,strict=True)]
            for journal,ranks in zip(tasks,ranked,strict=True)]


def authorize(part, signatures):
    need(part in SIZES)
    acquisition = HOME/"acquisition.jsonl"
    need(len(signatures)==(3 if part=="calibration" else 1))
    events = list(map(json.loads,checked(acquisition,signatures[0]).splitlines()))
    need(events[-1]["stage"]=="complete" and events[-1]["samples"]==30510)
    batches = [r for r in events if r.get("stage")=="vectors"]
    need([r["batch"] for r in batches]==list(range(102)))
    need(sum(r["count"] for r in batches)==30510)
    if part=="calibration":
        from evolve import verify, signature
        lock = json.loads(checked(HOME/"frozen.lock",signatures[2]))
        need(lock["method"]==signature(signatures[1]))
        verify(signatures[1],lock)


def make(part, signatures, wheel, cache, directory):
    authorize(part,signatures)
    target = HOME/(part+".json")
    events = HOME/(part+".jsonl")
    need(not target.exists())
    log(events,dict(stage="open",part=part,pins=signatures))
    try:
        source = HOME/"acquisition.jsonl"
        raw,index,rows,pools,selected = restore(wheel,cache,events)
        need(digest(pack(selected))==SELECTION and digest(pack(pools))==POOLS)
        features = vectors(selected,rows,directory,source,False)
        y = labels(raw,index,rows,selected,"fit")
        need(len(y)==8670 and sum(y.values())==2125)
        model = fit([(features[i],y[i]) for i in selected["fit"]])
        tasks = pools[part]
        need((len(tasks),sum(map(len,tasks)))==SIZES[part])
        rankings = rank(tasks,features,model)
        log(events,dict(stage="ranked",state="ok",part=part,orders=digest(pack(rankings))))
        authorize(part,signatures)
        truth = labels(raw,index,rows,selected,part)
        panel = join(tasks,rankings,truth)
        pin = save(target,panel)
        log(events,dict(stage="complete",state="ok",part=part,sha256=pin,
                        papers=len(truth),episodes=sum(map(len,tasks)),journals=len(tasks)))
        print(part,pin,len(truth),len(tasks),sum(map(len,tasks)),flush=True)
    except BaseException as exc:
        item = dict(stage="halt",state="failed",kind=type(exc).__name__,
                    lines=[frame.lineno for frame in traceback.extract_tb(exc.__traceback__)])
        log(events,item)
        print(item,flush=True)
        raise SystemExit(1) from None


if __name__ == "__main__":
    need(len(sys.argv) in (6,8))
    make(sys.argv[1],sys.argv[5:],*map(Path,sys.argv[2:5]))
