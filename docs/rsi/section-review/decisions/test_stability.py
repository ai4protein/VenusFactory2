import unittest
from itertools import product
from copy import deepcopy
import stability
import effects
from test_gate import journal


class Margins(unittest.TestCase):
    def test_crossed(self):
        entries=[journal(x) for x in product((1,-1,0),repeat=3)]
        clusters=[i//4 for i in range(len(entries))]
        base=list(effects.BASELINES.values())
        paths=[{k:base[(i+j)%5] for j,k in enumerate(effects.LABELS)} for i in range(3)]
        table=effects.report(entries,clusters,paths,[0,1,2],170)
        result=stability.margins(clusters,entries,table,paths,170)
        steps=[result[k]["estimate"] for k in ("first","second","third")]
        self.assertAlmostEqual(sum(steps),result["g3_vs_rotated"]["estimate"])
        self.assertAlmostEqual(steps[2]-steps[0],result["third_minus_first"]["estimate"])
        broken=deepcopy(table)
        broken["contrasts"]["g3_vs_g0"]["ci"][1]+=1
        with self.assertRaises(ValueError):
            stability.margins(clusters,entries,broken,paths,170)
