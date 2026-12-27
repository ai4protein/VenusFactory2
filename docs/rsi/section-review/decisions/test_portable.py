"""All inputs here are invented integers."""
from itertools import product
import unittest
from test_gate import journal
import gate
import portable as p


class Portable(unittest.TestCase):
    def test_only_difference_survives(self):
        for x,y,z in product((0,1,200000000000,2000000000000),repeat=3):
            old=[[[2,0,x],[1,1,y]],[[1,1,z],[2,2,x]]]
            new=[p.expand(p.compress(pair)) for pair in old]
            for t,a in product((1,2),(0,1)):
                self.assertEqual(gate.indicators(old[:t],a),gate.indicators(new[:t],a))
        for bad in ([0,0,2,1,-2000000000001],[False,2,2,2,0],[3,0,0,0,1]):
            with self.assertRaises(ValueError):
                p.expand(bad)

    def test_complete_sources(self):
        files={n:p.digest((p.ROOT/n).read_bytes()) for n in
               ("gate.py","diagnostics.py","independent.py","effects.py","DIAGNOSTICS.md","portable.py")}
        p.sources(files)
        for bad in ({},dict(files,unknown=""),dict(files,**{"gate.py":"a"*64})):
            with self.assertRaises(ValueError):
                p.sources(bad)
        del files["gate.py"]
        with self.assertRaises(ValueError):
            p.sources(files)

    def test_chain(self):
        def block(n):
            data=[journal((1,-1,1)) for _ in range(n)]
            return dict(groups=list(range(n)),sums=p.transform(data,p.compress))
        events=[dict(case="line-"+str(i+1)+"-g0",request=p.digest(gate.prompt().encode()),
                     status="invalid_expression",rule=None) for i in range(3)]
        data=dict(plan=p.digest((p.ROOT/"PLAN.md").read_bytes()),
                  panels=[block(n) for n in (15,15,15,40)],revisions=events)
        score,detail=p.numerical(data,100)
        self.assertFalse(score["primary"]["joint"])
        self.assertEqual(detail["primary"]["matched_steps"],[0,0,0])
        events[0]["request"]="0"*64
        with self.assertRaises(ValueError):
            p.numerical(data,100)
