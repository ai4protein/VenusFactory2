"""A full synthetic run, with independent path and numerical checks."""
from fractions import Fraction as Q
from random import Random
import unittest

import experiment as ex
import verify_paths


def invented():
    donors = [[ex.Program(ex.BASE)]+[ex.Program(dict(
        sample=["add", ["mul", 2+j, "h"], i+1], edit=["add","x",j],
        gate=["sub","g",j/4])) for j in range(4)] for i in range(3)]

    def score(b, i, p):
        token = int(ex.key(p)[:12],16)
        r = Random(200*token+10*b+i)
        return tuple(Q(r.randrange(11),5) for _ in range(3))+(Q(1,2),)

    blocks = [None]*13
    return ex.compute(blocks,donors,score)


class Integration(unittest.TestCase):
    def test_full(self):
        bank, ids, rows = invented()
        self.assertEqual(len(rows),5109)
        self.assertTrue(verify_paths.validate(bank,ids,rows))
        self.assertGreater(len(bank),13)
        self.assertTrue(any(row["choice"] == 2 for row in rows if row["arm"]=="both"))
        rows[-1]["gap"] = "-1"
        with self.assertRaises(ValueError):
            verify_paths.validate(bank,ids,rows)

    def test_oracles(self):
        rng = Random(83)
        for _ in range(9):
            groups = []
            for __ in range(3):
                ranks = zip(*(rng.sample(range(8),8) for j in range(6)))
                groups.append([list(row)+[rng.randrange(2)] for row in ranks])
            p = ex.Program(dict(sample=["add",2,["mul",4,"d"]],
                                edit=["add","x",["mul",0.2,"l"]],
                                gate=["sub","g",0.25]))
            self.assertEqual(ex.exact(p,groups),ex.oracle.exact(p.export(),groups))

    def test_duplicate(self):
        p = ex.Program(ex.BASE)
        def value(b,i,program):
            return (Q(1),Q(2),Q(0),Q(0))
        state, row, _ = ex.advance(ex.History(p,0),p,value,line=0,kind="live",arm="accept")
        self.assertEqual(state.stack,(p,))
        self.assertEqual(row["choice"],0)
        self.assertEqual(row["options"],[ex.key(p),None,None])
