"""Create or verify a committed numerical bank from the visible side only."""
import gc
import json
import sys

import numpy as np

import assignment as a
import features as f
from review_index import PRIVATE, DEVELOPMENT
from tally import digest, wire, ROOT, protect, need


PLAN = "d720a8fcef2427808d903765778ad6d0b62c1cb551c9aca7a1434651ade6caad"
PUBLIC = ROOT/"blind.json"
STORE = PRIVATE/"numeric"
MANIFEST = STORE/"manifest.json"
WIDTH = 1+len(f.FIELDS)


def encode(table):
    n = len(table.items)
    need(table.raw.shape==(n,len(f.FIELDS)) and table.raw.dtype==np.int64, "shape")
    data = np.empty((n,WIDTH),dtype="<i8")
    data[:,0] = table.items
    data[:,1:] = table.raw
    return data.tobytes()


def decode(blob, expected):
    need(len(blob)%(8*WIDTH)==0 and digest(blob)==expected,"table digest")
    values = np.frombuffer(blob,dtype="<i8").reshape(-1,WIDTH)
    items = tuple(map(int,values[:,0]))
    need(all(k>0 for k in items) and len(set(items))==len(items),"item identity")
    return f.Table(items,values[:,1:].astype(np.int64,copy=False))


def path(key):
    need(type(key) is int and key>0,"key")
    return STORE/(str(key)+".bin")


def read_table(key, manifest):
    p = path(key)
    need(p.is_file() and not p.is_symlink(),"table file")
    return decode(p.read_bytes(),manifest[str(key)])


def counts(tables):
    n = usable = empty = small = seedless = rows = 0
    bounds = np.zeros(66,dtype=np.int64)
    ties = np.zeros(len(f.FIELDS),dtype=np.int64)
    for seeds,table in tables:
        n += 1
        seedless += int(not seeds)
        nc = len(table.items)
        rows += nc
        empty += int(nc==0)
        small += int(nc<f.LIMIT)
        usable += min(f.LIMIT,nc)
        ranks = table.leaders()
        bounds += f.differences(ranks)
        if nc>f.LIMIT:
            for j,rank in enumerate(ranks):
                ties[j] += int((table.raw[:,j]>=table.raw[rank[-1],j]).sum()>f.LIMIT)
    slots = n*f.LIMIT
    return dict(questions=n,slots=slots,available=usable,missing=slots-usable,rows=rows,
                empty=empty,under_five=small,seedless=seedless,displaced=bounds.tolist(),
                cutoff_ties=ties.tolist(),
                mean_ceiling=100*int(bounds.sum())/(len(bounds)*slots) if slots else None,
                max_ceiling=100*int(bounds.max())/slots if slots else None)


def check(path, blob, create):
    if create:
        protect(path,blob)
    need(path.is_file() and not path.is_symlink() and path.read_bytes()==blob,"bank drift")


def produce(view, graph, shown, mask, create):
    need(digest((ROOT/"RANKING.md").read_bytes())==PLAN, "ranking plan")
    if create:
        STORE.mkdir(mode=0o700, exist_ok=True)
    need(STORE.is_dir() and not STORE.is_symlink() and not STORE.parent.is_symlink(), "bank path")
    index, report = {}, {}

    def computed(panel, network):
        for block in view["panels"][panel]:
            for key in block:
                record = shown[key]
                need(str(key) not in index and record["status"]=="covered" and
                     record["number"]==key and record["year"]==network.year,"wrong membership")
                seeds = record["seeds"]
                table = network.table(key,seeds)
                blob = encode(table)
                commitment = digest(blob)
                back = decode(blob,commitment)
                need(back.items==table.items and np.array_equal(table.raw,back.raw),"encoding")
                table.normalized()
                check(path(key),blob,create)
                index[str(key)] = commitment
                yield seeds,table

    for year in DEVELOPMENT:
        network = f.Graph(year,view["sources"],graph,*mask)
        for name in (("fit",) if year==2012 else ())+(str(year),)+(
                ("diagnostic",) if year==2020 else ()):
            detail = counts(computed(name,network))
            report[name] = dict(sources=len(network.docs),**detail)
            print(name,*(detail[k] for k in ("questions","rows","empty","seedless","missing",
                                           "mean_ceiling","max_ceiling")),flush=True)
        del network
        gc.collect()
    check(MANIFEST,wire(index),create)
    need(set(STORE.iterdir())=={path(int(i)) for i in index}|{MANIFEST},"bank members")
    summary = dict(plan=PLAN,schedule=digest(a.PUBLIC.read_bytes()),manifest=digest(wire(index)),
                   panels=report,methods=list(f.FIELDS))
    check(PUBLIC,wire(summary),create)
    return summary


def start(create):
    ready = a.visible.execute(a.screen.historical(),False)
    view = a.apply(ready,False)
    return produce(view,*ready[2:],create)


if __name__=="__main__":
    need(sys.argv[1:] in (["--create"],["--verify"]), "usage")
    start(sys.argv[1]=="--create")
