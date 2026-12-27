"""Isolated, chronological verifier for protected batches. No ranking logic."""
from pathlib import Path
import json
import sys

from protection import verify, PLAN
from review_index import DEVELOPMENT
from tally import ROOT, digest, wire, need, protect


BLIND = "02e457ceb95e4627896735af91e7a3131b5ffaf42c715c52aaab03d3963e477d"
MASK = "b4bf63bbecfe59dccf9a1c6c314f51de8add103e51703d9aad7a4fd1aee3e991"
ORIGIN = "ed8b72abf6839f615c6dac1c58768f1ca280ea398e84d284b5c313ed54957a37"
PANELS = tuple(map(str,DEVELOPMENT))


def read(p,commitment=None):
    need(p.is_file() and not p.is_symlink() and not p.parent.is_symlink(),"expected regular file")
    blob = p.read_bytes()
    if commitment is not None:
        need(digest(blob)==commitment,"file commitment")
    return blob


def data(p,pin):
    raw = read(p,pin)
    obj = json.loads(raw)
    need(raw==wire(obj),"document representation")
    return obj


def inputs(vault):
    need(vault.is_dir() and not vault.is_symlink(),"vault path")
    blind = data(ROOT/"blind.json",BLIND)
    schedule = data(ROOT/"assignment.json",blind["schedule"])
    view = data(vault/"assignment.json",schedule["assignment"])
    need(set(view["panels"])==set(PANELS)|{"fit","diagnostic"},"schedule panels")
    for name,blocks in view["panels"].items():
        need(digest(wire(blocks))==schedule["schedule"][name]["assignment"],"panel drift")
    return blind,schedule,view["panels"]


def selected(vault,g,*,diagnostic=False):
    need(type(g) is int and 1<=g<=5 and (not diagnostic or g==5),"phase")
    from trajectory import permissions
    gate = permissions(vault,g,diagnostic=diagnostic)
    _,schedule,panels = inputs(vault)
    read(ROOT/"MEASUREMENT.md",PLAN)
    read(ROOT/"eligibility.json",ORIGIN)
    masks = data(vault/"masks.json",MASK)
    mask = set(masks["excluded"]),set(masks["probes"])
    first = data(ROOT/"first_pass.json",schedule["first"])
    roster = data(vault/"first_pass.json",first["allocation"])
    requests = data(ROOT/"question_requests.json",schedule["questions"])
    need(requests["protocol"]==schedule["protocol"]==first["protocol"]==PLAN and
         requests["eligibility"]==schedule["first"],"phase commitments")
    plan = []
    for y in DEVELOPMENT:
        numbers = roster[str(y)]
        for offset in range(0,len(numbers),150):
            plan.append((y,numbers[offset:offset+150]))
    receipts = [r for r in requests["attempts"] if "shown" in r]
    names = ["diagnostic"] if diagnostic else (["fit"] if g==1 else [])+[PANELS[g-1]]
    ids = {name:{k for b in panels[name] for k in b} for name in names}
    need(len(set.union(*ids.values()))==sum(map(len,ids.values())),"phase overlap")
    take = set.union(*ids.values())
    retained = {}
    nonces = set()
    for (y,batch),r in zip(plan,receipts,strict=True):
        need(r["year"]==y,"year commitment")
        # Check all earlier nonces as well. No later batch is read.
        if y>DEVELOPMENT[g-1]:
            continue
        name = r["request"]+".json"
        result = verify(read(vault/"visible"/name),read(vault/"withheld"/name),r,batch,mask,nonces)
        if y==DEVELOPMENT[g-1]:
            for i in take.intersection(batch):
                need(i not in retained and result[i] is not None,"invalid membership")
                retained[i] = sorted(result[i])
    need(set(retained)==take,"missing assigned question")
    return gate,{name:{str(k):retained[k] for k in keys} for name,keys in ids.items()}


def isolate(vault,g,diagnostic):
    gate,selected_only = selected(vault,g,diagnostic=diagnostic)
    directory = vault/"scoring"
    directory.mkdir(mode=0o700,exist_ok=True)
    need(directory.is_dir() and not directory.is_symlink(),"scoring path")
    files = {}
    for name,items in selected_only.items():
        blob = wire(items)
        protect(directory/(name+".json"),blob)
        files[name] = digest(blob)
    protect(directory/("permit-"+("diagnostic" if diagnostic else str(g))+".json"),
            wire(dict(gate=gate,projections=files)))


if __name__=="__main__":
    need(len(sys.argv)==3 and sys.argv[2] in ("1","2","3","4","5","diagnostic"),"phase")
    specific = sys.argv[2]=="diagnostic"
    isolate(Path(sys.argv[1]),5 if specific else int(sys.argv[2]),specific)
