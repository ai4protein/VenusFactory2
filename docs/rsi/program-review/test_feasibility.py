"""Independent calculations on fictional menu outcomes."""
import unittest
from controls import controls, blind, decide, summary, development
from feasibility import display, inspect
from menu import AUDIT, DEN, Case
from test_menu import example


def synthetic(count=16):
    def item(k,l):
        feats=[0]*10
        if k:
            feats[k-1]=10000
        if k==l:
            return Case(tuple(feats),tuple(DEN//4-(DEN//50)*(x==l) for x in range(3)))
        return Case(tuple(feats),tuple(DEN//4+(DEN//100)*((x==k)-(x==l)) for x in range(3)))
    real=tuple(tuple(item(i%3,(i+1)%3) for i in range(18)) for j in range(count))
    mock=tuple(tuple(item(i%3,i%3) for i in range(18)) for j in range(count))
    return [(real,mock)]*4


class Support(unittest.TestCase):
    def test_information(self):
        flow=dict(support=20,sizes=[16]*8)
        record=inspect(flow,synthetic())
        self.assertTrue(record["advance"])
        self.assertEqual(record["counts"]["exercised"],[64]*3)
        self.assertEqual(record["changed"],64)
        self.assertEqual(record["distinct"],[0,0,0,64*18])
        self.assertAlmostEqual(record["room"],100)
        group=synthetic()[0][0]
        bad=inspect(flow,[(group,group)]*4)
        self.assertFalse(bad["advance"])
        self.assertFalse(bad["checks"]["visible"])
        self.assertFalse(bad["checks"]["rotated"])

    def test_shared_choices(self):
        wave=synthetic(1)[0]
        self.assertEqual(blind(wave[0]),blind(wave[1]))
        real=display(AUDIT,wave,"matched")
        assigned=display(AUDIT,wave,"reassigned")
        self.assertEqual(real["active"]["harmful"],[6,6,6])
        self.assertEqual(assigned["active"]["harmful"],[0,0,0])
        self.assertEqual(assigned["active"]["regret"],0)
        self.assertIsNone(display(AUDIT,wave,"absent"))

    def test_switch_equal_to_keep_is_not_harmful(self):
        c=Case((0,)*10,(DEN//4,DEN//4,DEN//5))
        self.assertEqual(c.harm(1),0)
        self.assertEqual(c.harm(0),DEN//20)

    def test_control_folds(self):
        data=development(example(4),synthetic(4))
        self.assertEqual(data["constants"],[0]*4)
        self.assertEqual(data["controls"]["keep"],data["controls"]["constant"])
        self.assertEqual(data["controls"]["audit"]["regret"],200)
        self.assertLess(data["controls"]["ridge"]["loss"],data["controls"]["keep"]["loss"])
