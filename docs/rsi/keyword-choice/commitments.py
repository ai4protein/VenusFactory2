"""Content commitments for complete prior inventories, without publishing items."""
import json
from hashlib import sha256
from pathlib import Path
import blind_collect as b
from frame_counts import HERE,digest,wire,need
from frame_ids import write
PUBLIC=HERE/"earlier_commitments.json"

def fingerprint(group):
    h=sha256()
    for k in sorted(group):
        d=k if isinstance(k,bytes) else str(k).encode("ascii")
        h.update(len(d).to_bytes(4,"big"))
        h.update(d)
    return dict(n=len(group),commitment=h.hexdigest())

def snapshot(history):
    ids,titles,dois,probes=history
    need(len(ids)==5,"history sources")
    return dict(projection=digest((HERE/"inventory.json").read_bytes()),
                numbers=[fingerprint(s) for s in ids],titles=fingerprint(titles),
                dois=fingerprint(dois),probes=fingerprint(probes))

if __name__=="__main__":
    _,history=b.eligible()
    counts=snapshot(history)
    write(PUBLIC,counts)
    print("complete",counts["titles"]["n"],counts["dois"]["n"])
