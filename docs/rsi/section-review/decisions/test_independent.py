from copy import deepcopy
from itertools import product
import unittest
import effects as e
from test_gate import journal
import independent as s


class Crosscheck(unittest.TestCase):
    def test_against_full_grid(self):
        rows=[journal(v) for v in product((-1,0,1),repeat=3)]
        for i,row in enumerate(rows):
            for p in row:
                for w in p:
                    w[0][2]=(i%5)*100000000000
                    w[1][2]=(i%3)*100000000000
        import gate
        custom=gate.policy("-03uoo +02pet -01bdo +01xoo","+01lvw -02coo +01doo")
        rules=[*gate.BASELINES.values(),custom]
        lines=[{k:rules[(i+j)%6] for j,k in enumerate(e.LABELS)} for i in range(3)]
        out=e.report(rows,list(range(len(rows))),lines,[0,1,2],100)
        checks=s.reference(rows,lines,out)
        self.assertEqual(len(checks),8)
        bad=deepcopy(out)
        bad["tables"]["g3_linked"]["actions"]["forced_back"]["net"]+=1
        with self.assertRaises(ValueError):
            s.reference(rows,lines,bad)

    def test_direction(self):
        base=[(False,False,0,1,2),(True,True,1,1,1)]
        new=[(True,False,2,2,2),(True,False,1,0,0)]
        result=s.difference(base,new)
        self.assertEqual(result["real"],2)
        self.assertEqual(result["forced"],-1)
        self.assertEqual(result["detail"]["new_install"]["carry"],1)
        self.assertEqual(result["detail"]["new_retain"]["lost"],1)
