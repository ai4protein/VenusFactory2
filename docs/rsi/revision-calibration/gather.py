"""Download article titles into disposable local feature projections only."""
from collections import Counter
from pathlib import Path
import json
import sys
import time
import traceback

from assign import ALLOWED, HOME, digest, guard, log, need, ordered, pack, read_part, restore, save
from collect import BATCH, Direct, build_opener, get, paper, partition, project


class Observe:
    """Capture a single response in memory while retaining the original retry logic."""
    def __init__(self, response, owner):
        self.response = response
        self.owner = owner

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.response.close()

    def __getattr__(self,name):
        return getattr(self.response,name)

    def read(self,n):
        self.owner.data = self.response.read(n)
        return self.owner.data


class Capture:
    def __init__(self):
        self.opener = build_opener(Direct())

    def open(self, request, timeout):
        self.data = None
        return Observe(self.opener.open(request,timeout=timeout), self)


def features(data, batch, rows):
    from title_models import project as convert
    reply = project(data,batch)
    need(set(reply) == set(batch))
    need(all(reply[i][2] == rows[i][2] and reply[i][1] == rows[i][1] for i in batch))
    titles = {r["id"]:r["title"] for r in json.loads(data)["resultList"]["result"]}
    need(all(paper(titles[i]) == rows[i][2] for i in batch))
    return [convert(titles[i]) for i in batch]


def vectors(selected, rows, directory, events, live):
    guard(selected, rows)
    ledger = [json.loads(line) for line in events.read_bytes().splitlines()]
    commits = {r["batch"]:r["projection"] for r in ledger if r.get("stage")=="vectors"}
    audit = lambda r: log(events,r)
    sender = Capture() if live else None
    keys = ordered("vf-title-02/", [i for p in ALLOWED for i in selected[p]])
    output = {}
    for j, start in enumerate(range(0,len(keys),BATCH)):
        batch = keys[start:start+BATCH]
        need(all(partition(rows[i][1]) in ALLOWED for i in batch))
        path = directory/f"features-{j:04d}.bin"
        if j in commits:
            need(not path.is_symlink() and digest(path.read_bytes()) == commits[j])
            saved = json.loads(path.read_bytes())
            need(saved["request"] == digest(pack(batch)))
            items = saved["features"]
        else:
            need(live and not path.exists())
            time.sleep(1)
            get(batch,j,audit,sender)
            items = features(sender.data,batch,rows)
            pin = save(path,dict(features=items,request=digest(pack(batch))))
            audit(dict(stage="vectors",state="ok",batch=j,count=len(items),projection=pin))
            if j%10 == 0:
                print(j+1,"batches of",(len(keys)+BATCH-1)//BATCH,flush=True)
        output.update(zip(batch,items,strict=True))
    need(len(output) == len(keys))
    return output


def run(wheel,cache,directory):
    directory = directory.resolve()
    need(HOME.parents[2] not in (directory,*directory.parents))
    directory.mkdir(exist_ok=True)
    events = HOME/"acquisition.jsonl"
    if events.exists():
        history = [json.loads(x) for x in events.read_bytes().splitlines()]
        need(history[-1]["stage"] == "halt")
    try:
        raw,index,rows,pools,selected = restore(wheel,cache,events)
        header,training = read_part(raw,index,rows,selected,"fit")
        counts = Counter(training.values())
        need(len(counts)==2 and len(str(header))<80 and all(len(str(x))<=40 for x in counts))
        coding = dict(stage="fit_coding",state="ok",column=header,
                      levels=sorted((str(x),n) for x,n in counts.items()))
        log(events,coding)
        print("Fit only",coding,flush=True)
        print("Episodes",{p:sum(map(len,t)) for p,t in pools.items()},flush=True)
        data = vectors(selected,rows,directory,events,True)
        log(events,dict(stage="complete",state="ok",samples=len(data)))
        print("Complete",len(data),flush=True)
    except BaseException as exc:
        item = dict(stage="halt",state="failed",kind=type(exc).__name__,
                    lines=[frame.lineno for frame in traceback.extract_tb(exc.__traceback__)])
        log(events,item)
        print(item,flush=True)
        raise SystemExit(1) from None


if __name__ == "__main__":
    need(len(sys.argv)==4)
    run(*map(Path,sys.argv[1:]))
