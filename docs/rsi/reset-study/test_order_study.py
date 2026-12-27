"""Reconcile every historical order and check the averaging unit."""
from collections import Counter
import json
from unittest import TestCase

import numpy as np

import check_order
import order_study as study


def compare(test, x, y):
    if isinstance(y,dict):
        test.assertEqual(set(x),set(y))
        for k,v in y.items():
            compare(test,x[k],v)
    elif isinstance(y,list):
        test.assertEqual(len(x),len(y))
        for a,b in zip(x,y):
            compare(test,a,b)
    elif isinstance(y,float):
        test.assertAlmostEqual(x,y,places=11)
    else:
        test.assertEqual(x,y)


class OrderTest(TestCase):
    def test_all_placements_balanced(self):
        scan = list(study.orders())
        self.assertEqual(len(set(scan)),90)
        for s in scan:
            self.assertEqual(sorted(s),list(range(6)))
            self.assertTrue(all(s[i] < s[i+1] for i in (0,2,4)))
        for start in (0,2,4):
            counts = Counter(order[start:start+2] for order in scan)
            self.assertEqual(len(counts),15)
            self.assertEqual(set(counts.values()),{6})
        example = np.arange(2*3*6).reshape(2,3,6)
        expanded = study.expand(example,scan)
        self.assertEqual(expanded.shape,(2,270,6))
        for i,order in enumerate(scan):
            np.testing.assert_array_equal(expanded[:,i::90,:],example[...,order])

    def test_exact_reconstruction_by_independent_voting(self):
        saved = json.loads((study.HERE/"order.json").read_bytes())
        reference = check_order.compute()
        detailed = check_order.detailed()
        for name in ("one","two"):
            compare(self,saved[name]["point"],reference[name])
            sweep = saved[name]["sweep"]
            expected = detailed[name]
            self.assertEqual(len(expected),90)
            keys = ["".join(map(str,x)) for x in saved["plans"]]
            self.assertEqual(len(set(keys)),len(keys))
            self.assertEqual(set(keys),set(expected))
            for key,row in zip(keys,sweep["values"],strict=True):
                compare(self,row[1:],[expected[key]["U"],expected[key]["D"]])
            self.assertEqual(sweep["axes"],list(study.p.COLUMNS))

    def test_replay_precision_and_scenarios(self):
        saved = json.loads((study.HERE/"order.json").read_bytes())
        compare(self,study.run(),saved)
