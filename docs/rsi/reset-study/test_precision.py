"""No external service or assessment file is used by these tests."""
from unittest import TestCase
import json

import numpy as np

import check_precision
import precision as p


class ResetPrecision(TestCase):
    def test_signed_half_ties(self):
        numerators = np.array([[4,12,20,-4,-12,-20,13,-13],[0]*8], dtype=np.int64)
        rounded, ties = p.journal_gain(numerators, [1]*8)
        self.assertEqual(rounded.tolist(),[0,2,2,0,-2,-2,2,-2])
        self.assertEqual(ties.tolist(),[True]*6+[False]*2)
        with self.assertRaises(ValueError):
            p.journal_gain(numerators,[7])
        with self.assertRaises(ValueError):
            p.journal_gain(numerators*10**11,[1]*8)

    def test_c_is_not_a_decision_field(self):
        with self.assertRaises(ValueError):
            p.choose(None, np.zeros((1,2,6), dtype=np.int64), False)
        a = np.asarray([[[3,2,1,-3],[3,2,100,40],[-2,1,5,1],[-2,1,-9,-1]]])
        w = np.zeros((1,1,22),dtype=np.int64)
        for pooled in (False,True):
            self.assertTrue(np.array_equal(p.choose(None,a,pooled),p.choose(w,a,pooled)[0,0]))
            w[..., :4] = -200
            w[..., 20] = -200
            self.assertTrue((p.choose(w,a,pooled)==0).all())
            w.fill(0)

    def test_paired_reassignment_and_refit(self):
        rows = np.asarray([[2,1,3,4,21,12],[5,7,2,-1,4,-5],[3,2,-4,-5,1,7],
                           [1,-7,2,1,1,2],[-1,-2,3,4,2,3]],dtype=np.int64)
        for position in (1,41):
            c = p.reassign(rows,list("abcde"),position,"trial")
            np.testing.assert_array_equal(c[0],rows[:,4:])
            for change in c[1:]:
                np.testing.assert_array_equal(change,rows[[1,0,2,4,3],4:])
            estimates = p.fit_terms(rows[:,:4],c)
            self.assertEqual(len(set(map(tuple,estimates[:,20:]))),1)
            together = p.fit_terms(np.repeat(rows[:,:4],2,axis=0),np.repeat(c,2,axis=1))
            np.testing.assert_array_equal(2*estimates,together)

    def test_fitted_sources_in_crossed_resample(self):
        # Duplicate source zero and drop source one. This must give the same
        # estimate as physically duplicating the original evidence.
        rng = np.random.default_rng(444)
        rows = rng.integers(-100,101,(4,3,9,6),dtype=np.int64)
        train = np.stack([[p.fit_terms(r[:,:4], p.reassign(r,list("abcdefghi"),1,2))
                           for r in path] for path in rows])
        tests = [rng.integers(-100,101,(7,5,6),dtype=np.int64) for _ in range(4)]
        y,_ = p.evaluate(tests,train,[2,0,1,1])
        z,_ = p.evaluate(tests,train[[0,0,2,3]],np.ones(4,dtype=int))
        np.testing.assert_array_equal(y,z)
        self.assertEqual(y.shape,(3,3,7,4))

    def test_archived_precision_and_scalar(self):
        def compare(actual, expected):
            if isinstance(expected,dict):
                self.assertEqual(set(actual),set(expected))
                for k,subtree in expected.items():
                    compare(actual[k],subtree)
            elif isinstance(expected,float):
                self.assertAlmostEqual(actual,expected,places=12)
            else:
                self.assertEqual(actual,expected)
        exact = json.loads((p.HERE/"precision_exact.json").read_bytes())
        first = json.loads((p.HERE/"precision.json").read_bytes())
        result = p.run()
        compare(result,exact)
        scalar = check_precision.compute()
        for k in ("one","two"):
            compare(result[k]["point"],scalar[k])
            for rule in ("pooled","conditional"):
                self.assertAlmostEqual(first[k]["point"][rule]["U"],scalar[k][rule]["U"],places=8)
        self.assertEqual(len(result["provenance"]["changes_from_first_run"]),8)
        self.assertNotEqual(first["one"]["point"]["pooled"]["U"],scalar["one"]["pooled"]["U"])
