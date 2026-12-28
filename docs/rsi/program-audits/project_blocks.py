"""Turn checked temporary projections into anonymous, disjoint ranking blocks."""
import sys

from collect import HERE, cache, digest, need, pack, save
from ranged import retrieve
sys.path.insert(0,str(HERE.parent/"revision-calibration"))
from title_models import fit
sys.path.pop(0)


def encode(data,training,development):
    selected = set(training).union(*(set(group) for group in development.values()))
    need(len(selected)==len(training)+sum(map(len,development.values())))
    by_key = {}
    days = {}
    for row,payload in data:
        key = row["i"]
        if key in selected:
            need(key not in by_key and payload is not None)
            vectors,label = payload
            need(type(label) is int and label in (0,1))
            by_key[key] = (vectors,label)
            days[key] = row["p"]
    need(by_key.keys()==selected)
    model = fit([by_key[i] for i in training])
    panel = []
    ties = [0,0]
    strict = set()
    for journal,ids in sorted(development.items()):
        blocks = []
        for off in range(0,len(ids)-23,24):
            block = []
            a,b = [int(days[ids[off+h]]==days[ids[off+h+1]]) for h in (7,15)]
            ties[0] += a
            ties[1] += b
            if not (a or b):
                strict.add(journal)
            for start in (off,off+8,off+16):
                keys = ids[start:start+8]
                ranks = model.rank([by_key[i][0] for i in keys])
                block.append([ranks,[by_key[i][1] for i in keys]])
            blocks.append(block)
        if blocks:
            panel.append(blocks)
    count = sum(map(len,panel))
    flow = dict(training=len(training),training_hits=sum(by_key[i][1] for i in training),
                journals=len(panel),blocks=count,tail=sum(map(len,development.values()))-24*count,
                ties=ties,strict_journals=len(strict),capacity=max(map(len,panel)),
                flags=[sum(sum(t[k][1]) for group in panel for t in group) for k in range(3)],
                panel=digest(pack(panel)))
    return panel,flow


if __name__=="__main__":
    if sys.argv[1:]!=["--project"]:
        raise SystemExit("Use --project after protocol freeze and ledger review")
    panel,flow = encode(*retrieve(cache()))
    save(HERE/"blocks.json",panel)
    save(HERE/"flow.json",flow)
    print(pack(flow).decode())
