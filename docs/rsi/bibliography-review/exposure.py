"""Blind sensitivity to previous publication exposure.

Recompute rankings after removing earlier papers from both the graph and
the already split seed lists. Never resplit or draw a replacement question.
"""
from pathlib import Path
import gc
import sys

from bank import encode, decode, counts
from features import Graph
from release import ROOT, MASK, BLIND, data, inputs, read, PANELS
from tally import need, wire, protect, digest


def projections(root,receipts,field):
    seen = set()
    for r in receipts["attempts"]:
        if field not in r:
            continue
        need(r["status"]==200,"source response")
        path = root/(r["request"]+".json")
        items = data(path,r[field])
        need(len(items)==r["count"],"collection size")
        for item in items:
            k = item["number"]
            need(k not in seen,"duplicate document")
            seen.add(k)
            yield k,(r["year"],item)


def remove(seeds,excluded):
    return [i for i in seeds if i not in excluded]


def masked(vault):
    inventory = data(vault/"masks.json",MASK)
    prior = set(inventory["previous"])
    mask = prior.union(inventory["excluded"]),set(inventory["probes"])
    return prior,mask


def generate(vault):
    _,schedule,panels = inputs(vault)
    view = data(vault/"assignment.json",schedule["assignment"])
    first = data(ROOT/"first_pass.json",schedule["first"])
    sources = data(ROOT/"background_requests.json",first["sources"])
    visible = data(ROOT/"question_requests.json",schedule["questions"])
    graph = dict(projections(vault/"background",sources,"saved"))
    shown = dict(projections(vault/"visible",visible,"shown"))
    previous,mask = masked(vault)
    folder = vault/"sensitivity"
    folder.mkdir(exist_ok=True,mode=0o700)
    need(not folder.is_symlink(),"numeric path")
    entries = {}
    totals = {}

    def compute(name,network):
        for block in panels[name]:
            for k in block:
                y,row = shown[k]
                need(y==network.year==row["year"] and row["status"]=="covered" and
                     k==row["number"] and str(k) not in entries,"membership")
                seeds = remove(row["seeds"],previous)
                table = network.table(k,seeds)
                need(previous.isdisjoint(table.items),"mask drift")
                blob = encode(table)
                entries[str(k)] = digest(blob)
                protect(folder/(str(k)+".bin"),blob)
                yield seeds,table

    for y in PANELS:
        network = Graph(int(y),view["sources"],graph,*mask)
        for name in ([y,"fit"] if y=="2012" else [y,"diagnostic"] if y=="2020" else [y]):
            totals[name] = counts(compute(name,network))
            print(name,*(totals[name][k] for k in ("questions","rows","empty","missing")),flush=True)
        del network
        gc.collect()
    protect(folder/"index.json",wire(entries))
    receipt = dict(mask=MASK,blind=BLIND,panels=totals,manifest=digest(wire(entries)))
    protect(folder/"summary.json",wire(receipt))
    print(digest(wire(receipt)))


def examples(vault,name,projection,locked,previous):
    _,_,panels = inputs(vault)
    folder = vault/"sensitivity"
    doc = data(folder/"summary.json",locked)
    need(doc["mask"]==MASK and doc["blind"]==BLIND,"sensitivity contract")
    entries = data(folder/"index.json",doc["manifest"])
    need(set(projection)=={str(k) for block in panels[name] for k in block},"coverage")
    for b,block in enumerate(panels[name]):
        for k in block:
            table = decode(read(folder/(str(k)+".bin")),entries[str(k)])
            yield b,table,frozenset(remove(projection[str(k)],previous))


if __name__=="__main__":
    need(len(sys.argv)==3 and sys.argv[1]=="--blind","arguments")
    generate(Path(sys.argv[2]))
