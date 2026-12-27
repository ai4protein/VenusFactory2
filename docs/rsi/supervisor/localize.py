"""Post hoc check of the only moving decisions under prompt reassignment."""
from collections import Counter
from itertools import permutations
import json

import check
from check_permutations import assignments, feedback, predict, earned


def locate():
    waves, _ = check.history(json.loads(check.LEDGER.read_bytes()), "sham")
    second = waves[1]
    check.require(all(x+y > 0 for x,y,_,_ in second.values()), "G2 stratum")
    check.require([i for i, (_,_,b,c) in second.items() if b<=0] == [3], "G2 trial")
    check.require([i for i, (_,_,b,c) in second.items() if c>0] == [3], "G2 continuation")
    paths = sorted(second)
    # Keep G2 recipient 3's donor visible. Integrate over all assignments elsewhere.
    groups = Counter()
    for order in permutations(paths):
        frontier = Counter({("",(0,)*6):1})
        for g, wave in enumerate(waves[:4], 1):
            maps = [dict(zip(paths,order))] if g == 2 else assignments(wave, "all")
            updated = Counter()
            for (past,state), count in frontier.items():
                a,k = predict(wave,state)
                for donors in maps:
                    change = feedback(wave,k,donors)
                    after = tuple(x+y for x,y in zip(state,change,strict=True))
                    updated[past+a,after] += count
            frontier = updated
        sequences = Counter()
        for (past,state), count in frontier.items():
            a,_ = predict(waves[4],state)
            sequences[past+a] += count
        check.require(len(sequences)==1 and sum(sequences.values())==288, "varied within G2 map")
        groups[order[3]==3, next(iter(sequences))] += 288
    check.require(len(groups)==2, "expected two traces")
    actual, alternative = [next(a for same,a in groups if same==v) for v in (True,False)]
    changed = [divmod(i,4) for i,(a,b) in enumerate(zip(actual,alternative,strict=True)) if a!=b]
    check.require(changed == [(3,0),(3,3),(4,1)], "changed positions")
    effect = earned(waves,alternative)-earned(waves,actual)
    for g,i in changed:
        check.require((actual[4*g+i],alternative[4*g+i]) == ("A","W"), "direction")
    check.require(effect == -sum(waves[g][i][3] for g,i in changed)/32, "gain difference")
    return dict(same=groups[True,actual], other=groups[False,alternative],
                effects=[(g+1,i,str(-waves[g][i][3]/32)) for g,i in changed],
                difference=str(effect))


if __name__ == "__main__":
    print(json.dumps(locate(), sort_keys=True))
