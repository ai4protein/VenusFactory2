"""Post hoc attribution for transfer on the same ten development groups."""
from fractions import Fraction as Q
from itertools import permutations
import json

import audit_operator_transfer as scalar
import operator_readout as rd
import operator_rules as core
from refit import require, mean, HERE, read
from reader import wire, digest, save

PARTS = ("update","entry","keep")
INTERVALS = ((1,2),(2,3),(3,4),(4,5),(1,3),(3,5),(1,5))


def split(cells):
    require(set(cells)==set(range(8)),"all eight combinations")
    result = [Q()]*3
    for order in permutations(range(3)):
        at = 0
        for part in order:
            next_mask = at | (1 << part)
            result[part] += (cells[next_mask]-cells[at])/6
            at = next_mask
    require(sum(result)==cells[7]-cells[0],"additive attribution")
    return dict(zip(PARTS,result,strict=True),change=cells[7]-cells[0])


def run(report):
    bank = core.build(range(40,50))
    cache,details,totals = {},{},{}
    def key(program):
        code = digest(wire(program))
        if code not in cache:
            outcome = rd.summary(program,bank)
            outside = scalar.evaluate(program)
            record = cache[code] = {}
            for m in core.MODELS:
                score = Q(outcome[m]["values"]["gain"])
                require(score==outside[m]["gain"],"independent hybrid")
                record[m] = str(score)
        return code
    def cube(earlier,later):
        pair = [report["trees"][k] for k in (earlier,later)]
        ids = [key({k:pair[(mask>>i)&1][k] for i,k in enumerate(PARTS)}) for mask in range(8)]
        require(ids[0]==earlier and ids[-1]==later,"endpoints")
        by_model = {}
        for m in core.MODELS:
            for idx in (0,7):
                require(cache[ids[idx]][m]==report["stats"][ids[idx]][m]["gain"],"replicated transfer")
            costs = split({i:Q(cache[k][m]) for i,k in enumerate(ids)})
            by_model[m] = {k:str(v) for k,v in costs.items()}
        return dict(keys=ids,attribution=by_model)
    for mode in rd.MODES:
        for left,right in INTERVALS:
            name = f"{mode}/{left}-{right}"
            cohort = details[name] = {}
            for p in rd.op.SEQS:
                chain = report["paths"][f"{p}-linked"][mode]
                cohort[str(p)] = cube(chain[left],chain[right])
            totals[name] = {m:{k:str(mean(Q(row["attribution"][m][k]) for row in cohort.values()))
                               for k in (*PARTS,"change")} for m in core.MODELS}
    scores = {key:{m:dict(gain=v) for m,v in results.items()} for key,results in cache.items()}
    return dict(source=digest(wire(report)),parts=list(PARTS),scores=scores,cubes=details,means=totals)


if __name__=="__main__":
    result = run(json.loads(read(HERE/"operator_readout.json")))
    save(HERE/"decomposition.json",result)
    print(len(result["scores"]),"distinct version combinations")
    for name,models in result["means"].items():
        if "submitted" in name or name=="installed/3-5":
            print(name,[[round(float(Q(x)),6) for x in r.values()] for r in models.values()])
