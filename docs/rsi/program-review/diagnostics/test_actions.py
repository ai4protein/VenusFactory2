"""Counterexamples where a locally helpful action is harmful relative to another switch."""
import unittest

from diagnostics.actions import ablate, change, parts, resolve
from menu import Case, DEN, Selector


class Diagnostics(unittest.TestCase):
    def test_restore(self):
        active=Selector(dict(install=0.2,restore=0.3))
        # Restoring beats keep, yet adopting the new program is even better.
        case=Case((0,)*10,(DEN//2,0,DEN//4))
        groups=[[(case,2,active)],[(case,2,active)]]
        out=ablate(groups,2)
        self.assertEqual(out["gain"],-2500)
        self.assertEqual(out["beat_keep"],2)
        self.assertEqual(out["worse"],2)
        self.assertEqual(out["omit"],[-2500,-2500])
        self.assertEqual(ablate(groups,1)["gain"],0)
        self.assertEqual(parts(case,2),(0,0,0,DEN//4))

    def test_zero_effect(self):
        case=Case((0,)*10,(0,0,0))
        active=Selector(dict(install=1,restore=0))
        groups=[[(case,1,active)]]*2
        self.assertEqual(ablate(groups,1)["equal"],2)
        counts=change(groups,[[(case,0,None)]]*2)
        self.assertEqual(counts["tied_changes"],2)
        self.assertEqual(counts["gain"],0)
        self.assertEqual(counts["routes"]["10"],[2,0])

    def test_offsets(self):
        a=Case((0,)*10,(0,DEN//2,DEN//4))
        b=Case((0,)*10,(DEN//2,0,DEN//4))
        actual=change([[(a,0,None)],[(b,0,None)]],[[(a,1,None)],[(b,1,None)]])
        self.assertEqual((actual["gain"],actual["better"],actual["worse"]),(0,1,1))
        self.assertEqual(actual["parts"],[2500,-2500,0,0])
        self.assertEqual(actual["omit"],[-5000,5000])

    def test_record_mismatch(self):
        active=Selector(dict(install=0,restore=0))
        case=Case((0,)*10,(0,0,0))
        with self.assertRaises(ValueError):
            list(resolve([active]*3,[[[1]]]*3,[[case]]))
