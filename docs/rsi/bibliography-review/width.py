"""Fixed-offer sensitivity to the changing width of the reading blocks."""
from pathlib import Path
import sys

import evaluation as ev
import trajectory as tr
import learning as l
import writing as w
import episodes as e
import check_path
from tally import protect, wire, need, digest


def one(examples):
    last = -1
    for index,table,labels in examples:
        if index!=last:
            need(index==last+1,"block order")
            yield index,table,labels
            last = index


def compare(vault,g):
    tr.accepted(vault,g)
    tr.advance(vault,g)
    states,_,_,calls = tr.advance(vault,g-1,next_live=False)
    gate = tr.permissions(vault,g)
    full = tr.data(tr.snapshot(vault,g),None)
    fitted = full["fitted"]
    rows = one(ev.examples(vault,full["panel"],gate))
    panel,blocks = ev.panel(rows,fitted["slopes"],fitted["reference"])
    submitted = w.submissions(calls)
    _,decisions,paths = e.step(states,submitted,g,panel=panel)
    programs = {l.fingerprint(l.START):l.START}
    for a in w.ARMS:
        for i,(_,prior) in enumerate(states[a]):
            for p in (prior,submitted[a][i]):
                if p is not None:
                    programs[l.fingerprint(p)] = p
            for k in ("parent","status","program"):
                need(decisions[a][i][k]==full["decisions"][a][i][k],"offer drift")
    for k,path in paths.items():
        check_path.verify(programs[k],path,1)
    if all(b["questions"]==1 for b in full["blocks"]):
        need(wire(decisions)==wire(full["decisions"]) and wire(paths)==wire(full["paths"])
             and wire(blocks)==wire(full["blocks"]),"unit width")
    return dict(generation=g,panel=full["panel"],prior=digest(wire(full)),
                blocks=blocks,paths=paths,decisions=decisions)


if __name__=="__main__":
    need(len(sys.argv)==3 and sys.argv[2] in ("1","2","3","4","5"),"scope")
    root = Path(sys.argv[1])
    result = compare(root,int(sys.argv[2]))
    protect(root/("width-"+sys.argv[2]+".json"),wire(result))
    print(digest(wire(result)))
